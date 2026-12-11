# Changelog

All notable RefAs changes are documented here. RefAs follows semantic versioning.

## Unreleased

## 2.6.0 — 2026-12-12

RefAs now fits editable surfaces to measured references, keeps attachments
aligned during edits and checks clearances inside assembled parts. Existing
projects and command lines remain compatible. See the [release record](https://github.com/ictseoyoungmin/refas/issues/552)
for publication and verification of the downloaded package.

### Assembly and native revisions

- Check axial clearance between a moving hub and each stop on selected
  annular tracks with `joint.check_axial_stop`. The installed hinge example
  measures both sides through a full opening and return
  ([#557](https://github.com/ictseoyoungmin/refas/issues/557)).

- Inspect the radial fit of a shaft or tube in each named receiver with
  `joint.check_axial_fit`. Sample the finished walls at explicit depths
  and report where support or clearance fails
  ([#555](https://github.com/ictseoyoungmin/refas/issues/555)).

- Preserve Blender matrix properties such as Hook inverse transforms in
  native save, reopen and object protection. Previously these values could
  prevent a checkpoint from being written
  ([#553](https://github.com/ictseoyoungmin/refas/issues/553)).

### Wall integrity

- Add opt-in `require_oriented=True` to inward wall repair. Inspect both
  layers without edits at zero budget, or fit reversed projections even
  on crossing-free walls. Existing callers keep the local default
  ([#550](https://github.com/ictseoyoungmin/refas/issues/550)).

- Rank inward wall repairs by evaluated exterior travel, normal turns and
  bend changes. Add optional `max_exterior_move` and peak locations. The
  existing turn limit now includes triangles on both diagonal splits, so a
  twisted face may newly return `blocked`. Reject edits with reversed
  or collapsed inner projections in the changed area. Retry a smaller step
  when a temporary solver probe collapses a narrow edge. No saved data migration
  ([#548](https://github.com/ictseoyoungmin/refas/issues/548)).

- Repair local inward Solidify folds within a cage displacement budget.
  Check the resulting wall and restore the original on failure
  ([#546](https://github.com/ictseoyoungmin/refas/issues/546)).

### Shape fitting and surface attachments

- Keep flexible mesh skins and Bezier trim on an edited panel with native
  modifiers, a bounded group install and a post-edit control check
  ([#544](https://github.com/ictseoyoungmin/refas/issues/544)).
- Refit named rigid inserts and companions with their blind seats after
  editing a shell. Check bearing gaps, sampled material and evaluated
  interference, restoring the batch on failure ([#542](https://github.com/ictseoyoungmin/refas/issues/542)).
- Add optional `PCHIP` interpolation to keep each rail coordinate within
  adjacent section values, including flat spans. Existing `CUBIC` and
  `LINEAR` behavior is unchanged ([#540](https://github.com/ictseoyoungmin/refas/issues/540)).
- Fit selected cage vertices to measured surface distances and orthographic
  profiles after native modifiers. Check finite protected samples and restore
  the original cage on failure ([#538](https://github.com/ictseoyoungmin/refas/issues/538)).
  Existing cage edits, CLI commands and saved native projects remain compatible.

### Distribution and limits

The GitHub Release contains the installable TGZ and SHA-256 file. The
publisher checks both public downloads against the prepared assets and
installs the downloaded archive in a fresh directory. The package includes
41 skill files and 45 files overall. Gap measurements are sampled. They do
not certify fastening, continuous collision clearance or load capacity.
Whole-reference likeness, intermittent native diagnostic rendering failures
and a matched time and cost study remain open in [2.7.0](https://github.com/ictseoyoungmin/refas/milestone/17).

## 2.5.0 — 2026-12-07

Release record [#536](https://github.com/ictseoyoungmin/refas/issues/536) tracks exact-main publication and installation of the actual public archive. Existing saved projects remain readable without migration. Source-form acceptance remains separate from this release.

### Still WebP source review

- Review the captured WebP original directly, retaining its raw digest, EXIF coordinate transform, ICC-to-sRGB conversion and alpha. The Aurora reference evaluation reproduced the prior PNG/JPEG-only rejection and verified whole/detail native comparison using the original bytes ([#535](https://github.com/ictseoyoungmin/refas/issues/535)).
- Check WebP container length, animation flags and canvas dimensions before native codec allocation; retain the 64-megapixel decode limit and add a 256-MiB encoded WebP limit. Reject animated, malformed, changed-source and over-budget input before capture.
- Report available codecs through `doctor --check-review`. A Pillow build without WebP can still review PNG/JPEG; a WebP request fails explicitly before native work. No schema, saved-project, geometry-helper or package-allowlist change is required.
- Evaluate actual source-bound vehicle revisions, enlarged intake/lamp regions and native/export motion. The working models retain visible source differences and unresolved assembly clearance; this release does not certify professional asset readiness. General source likeness #456, rendering #448 and timing/cost #436 remain open in milestone 2.6.0.

### Authoring instruction graph

- Reorganize the installed workflow around reference breakdown, blockout, primary/secondary form construction, matched comparison, interface fit and finishing ([#533](https://github.com/ictseoyoungmin/refas/issues/533)). Give the entry sole ownership of stage transitions and control-edit versus reconstruction decisions.
- Separate source/form analysis, native surface recipes and assembly fit/kinematics. Remove repeated workflow prose from operation guides while retaining executable examples, coordinate domains and API limits. Update catalogue destinations and copied-guide tests together.
- Add one surface-construction guide: **40 installed skill files / 44 package files**. Runtime APIs, saved projects and source version remain unchanged; instruction routing is not evidence of improved model likeness.

### Original reference comparison and native feedback

Capability [#531](https://github.com/ictseoyoungmin/refas/issues/531) adds an observation path without migrating saved projects or approving source resemblance.

- Add read-only `review` for original images and committed native revisions, with an explicit optional baseline. Keep the native bytes, HEAD and revision sequence unchanged; publish only the current report and board outside immutable revisions.
- Add strict review/v3 fixed perspective/orthographic camera snapshots, canonical EXIF source coordinates, source-frame crops, overlapping context/target/protected regions, grids and true high-resolution detail rerenders. Preserve camera film aspect through odd raster dimensions and record actual crop transforms.
- Measure tri-state silhouettes, missing/excess coverage, symmetric contour displacement, explicit native landmarks, projected distances/ratios/angles, separate scanline spans and annotated through-gaps. Preserve unknown boundaries, visibility failures, unsupported surface bindings and resolution uncertainty; no aggregate quality score or automatic likeness PASS.
- Use opaque evaluated geometry masks independently of material transparency, with explicit subjects and retained context occlusion. Expose same-basis source/baseline/candidate observations and keep assembly/function judgments separate.
- Capture review provenance through `run --feedback`; reject changed native/source inputs and retain required annotation resources by digest. Allow identical restored native bytes, record changed comparison bases and derive latest-review freshness without an authoritative approval state.
- Keep Pillow optional and lazy, with `doctor --check-review`, bounded host processing, exact immutable capture reuse, safe output replacement and v2/compare compatibility. Add original-comparison discovery and a whole → detail → correction → whole/protected-region loop to the skill.
- Align package, Python and plugin source identities at 2.5.0; the original-comparison addition initially contained 39 skill files and 43 package files. Release publication remains separate; unresolved general source likeness #456, renderer stability #448 and prospective cost evidence #436 retain their criteria.

## 2.4.1 — 2026-12-06

Release record [#529](https://github.com/ictseoyoungmin/refas/issues/529), assembly correction [#528](https://github.com/ictseoyoungmin/refas/issues/528). Existing native projects remain readable without migration.

### Native assembly intersections

- Add evaluated native surface inspection for actual part crossings, coplanar overlap, closed-surface containment and self-intersection. Broad-phase bounds select candidates; geometric predicates determine findings. Record complete counts and bounded witnesses, distinguish material cavities and receiving-face contact, and expose computational or volume-interpretation limits instead of reporting an unqualified clear result.
- Expose `inspect --intersections` for a whole scene or selected parts against their scene neighbors. Add named control/frame states through `--intersection-spec`, always retain the saved state, and restore controls after observation. State coverage is explicitly sampled, never continuous-motion certification.
- Require concrete object pairs, finding kinds, finite world-space regions and reasons for intentional-contact acknowledgement. The complete intersection primitive or contained component must fit the declared region; raw findings remain visible. No parent- or name-based blanket exclusions are provided.
- Record whole-scene intersection observations on every delivery. Add `--require-clear-intersections` to withhold unresolved or incomplete GLB output while retaining a recoverable native edit. Compatible non-strict prototype export returns an explicit assembly status; file creation and geometry acceptance remain separate.

### Authoring and distribution

- Connect `mesh intersection`, `collision`, `메시 겹침` and `관통 검사` to the installed checker and executable CLI examples. The skill's handoff example uses strict delivery and covers preserved parts, real hollow walls and declared motion states.
- Keep single-object topology and unsigned anchor-gap observations distinct from assembly intersection inspection. Maintain the component map for both new modules, their worker/project consumers, guide routes and package entries.
- Align package, Python, README and plugin identities at **2.4.1**, with **35 installed skill files / 39 package files**. Preserve the exact-main manual publisher and versioned TGZ/SHA-256 distribution.
- Retain whole-reference fidelity [#456](https://github.com/ictseoyoungmin/refas/issues/456), intermittent rendering [#448](https://github.com/ictseoyoungmin/refas/issues/448) and prospective timing/cost [#436](https://github.com/ictseoyoungmin/refas/issues/436). Intersection observations do not establish source likeness, support strength or continuous dynamic clearance.

## 2.4.0 — 2026-12-06

Release record [#526](https://github.com/ictseoyoungmin/refas/issues/526). Existing native projects, revision history and default action export remain compatible. The minor version includes the optional authoring APIs accumulated since 2.3.2; publication and downloaded-package verification are recorded separately.

### Reference-controlled primary form

- Revise the enclosing-form example to author geometric curvature in both directions through interior cage controls while retaining selected planar fields and creases. The real mouth, receiving walls, seat and insert retain their shared relationship through a saved native edit. Connect curved-enclosure intents to the executable example without adding a runtime API or generator ([#526](https://github.com/ictseoyoungmin/refas/issues/526)). This guide correction is evaluated through actual construction, editing and source-bound visual evidence; it does not itself establish original-reference fidelity.
- Build the surrounding shape and opening together before adding receiving geometry or splitting fitted inserts. Keep free and seated edges distinct, and revise the primary bodies and openings from an actual render before repeated detail. Preserve working motion while replacing an exterior that failed likeness review, then recheck visible form after clearance edits ([#524](https://github.com/ictseoyoungmin/refas/issues/524)).
- Make interior shoulder and break controls independently editable from outer silhouettes and openings. Shared native boundaries join an asymmetric aperture, integral return and adjoining planar, angular and curved face regions. Saved host edits also revise the attached supports and trim ([#514](https://github.com/ictseoyoungmin/refas/issues/514), [#520](https://github.com/ictseoyoungmin/refas/issues/520)).
- Make sparse native cages executable with a shared crease, true aperture, selected crease weights and retained Subdivision/Solidify. Existing local cage edits can retain an optional enabled Catmull-Clark Subdivision prefix ahead of supported finish modifiers, preserving native topology and attributes. Unequal or zero subdivision levels and unsupported stacks reject before mutation; cage bounds do not certify the evaluated skin ([#508](https://github.com/ictseoyoungmin/refas/issues/508), [#512](https://github.com/ictseoyoungmin/refas/issues/512)).
- Add optional `reference_space.triangulate_landmark` for an explicitly corresponding physical feature in authored camera views. Return ordinary coordinates with reprojection/ray residuals; reject insufficient angular separation, behind-camera points and excess selected pixel error. Different frame aspects use supplied scenes without altering the caller. Keep view-dependent silhouettes, camera calibration and inferred depth as explicit authoring decisions ([#506](https://github.com/ictseoyoungmin/refas/issues/506)).

### Receiving surfaces and functional assemblies

- Add optional `joint.cut_axial_passage` and `joint.bind_joint` for explicitly named receiving paths and native revolute/slider assemblies. Retain independent receiver cages, co-moving cutters, neutral world placement, nested local controls and rollback. Discovery exposes the callables and supported-joint example. Interpret basic and source-visible functions before repeated detail; the author constructs the supports and checks relevant combined poses ([#522](https://github.com/ictseoyoungmin/refas/issues/522)).
- Connect mating-part, fastener and material-wall intents to executable native construction and saved edits. Build actual inward Solidify walls and through-shell apertures. A shared axis/span edit reaches each named receiver, its support and both pin ends while keeping exterior controls independent. Surface mounting consumes authored seats and backing; it does not create them ([#516](https://github.com/ictseoyoungmin/refas/issues/516), [#518](https://github.com/ictseoyoungmin/refas/issues/518), [#520](https://github.com/ictseoyoungmin/refas/issues/520)).
- Correct `seat_support_faces` dependency feedback by evaluating the native update before accepting a fit and verifying world frames, mesh identities, face correspondence and receiving geometry. Restore original source coordinates and reevaluate when a dependency invalidates the proposal. Preserve safe parent relationships, disabled modifiers and the existing signature ([#516](https://github.com/ictseoyoungmin/refas/issues/516)).
- Add optional `surface_patch.edit_lapped_shells` to revise compatible saved cover/receiver pairs together at selected stations. World-space lip, outward, wall-thickness, overlap and clearance controls preserve unrelated exterior rails, topology, attributes and modifiers. Both proposals validate before mutation and failed updates restore both cages. Dimensions describe the basis cage; arbitrary correspondence and global clearance remain outside this operation ([#504](https://github.com/ictseoyoungmin/refas/issues/504)).

### Delivery and distribution

- Add opt-in `--animation-mode scene` to `run` and `deliver` for one frame-sampled clip of the authored scene range, including supported driver/constraint-derived transforms. Preserve the default `actions` mode and editable native controls. Verify exported intermediate playback, duration and intended consumer behavior separately ([#522](https://github.com/ictseoyoungmin/refas/issues/522)).
- Give retained worker scene reports a finite 32 MiB read budget at publication and comparison while control/result/import JSON stays at 8 MiB. Bound both the actual read and file-size check; oversized, malformed and unsafe reports still reject before publication. This changes neither geometry nor project format ([#510](https://github.com/ictseoyoungmin/refas/issues/510)).
- Align package, Python and plugin identities at **2.4.0**, with **33 installed skill files / 37 package files**. Retain the versioned GitHub Release TGZ/SHA-256 channel, exact-main manual publication gate, isolated npm installation and copied Python execution without Node or site packages.
- Preserve the earlier rejected models, separate fresh-build trials and directed continuations. Guide execution and package integrity do not close whole-reference fidelity [#456](https://github.com/ictseoyoungmin/refas/issues/456), intermittent rendering [#448](https://github.com/ictseoyoungmin/refas/issues/448) or prospective timing/cost [#436](https://github.com/ictseoyoungmin/refas/issues/436). Native controls and sampled clips do not certify physical load-bearing or continuous collision clearance.

## 2.3.2 — 2026-12-04

Release record [#502](https://github.com/ictseoyoungmin/refas/issues/502); implementation [#501](https://github.com/ictseoyoungmin/refas/issues/501). Existing helper calls, native projects, revision history and delivery remain compatible.

- Correct initial-form guidance that overemphasized crowned shells. Establish the main mass, openings and major plate boundaries, then preserve each part's broad faces, angular breaks and source-supported curved regions. Keep exterior design independent of the receiving carrier while coordinating adjoining faces, seats and supports through shared spatial interfaces. Keep wall thickness, stand-off and bevel separate.
- Replace the repeated crowned example with distinct synthetic mixed planar/angular/curved sections. Existing section and shared-boundary constructors keep their algorithms and native editability; no universal panel shape or fixed modeling-method priority is introduced.
- Add optional `reference_space.image_to_plane` and `project_to_image` authoring controls using Blender's native camera projection and an explicitly chosen world plane. Support full-frame PERSP/ORTHO cameras, image aspect and camera shifts. The helper does not calibrate a camera, infer depth or create a mesh.
- Demonstrate neighboring face directions sharing a 3D crease instead of extruding unrelated image outlines. Construct an opening's empty volume from outside the host at the Boolean's insertion stage through its intended depth; explain how to keep later shells and supports outside that aperture.
- Make planar, angular and curved shell intents discover applicable cage, patch and section alternatives in English and Korean. Route image landmarks to the explicit camera/plane controls.
- Package 32 installed skill files and 36 files overall. The release record tracks native helper checks, visual evidence and public downloaded-package verification separately. The final corrected-package first-build failed source-fidelity review; its frozen result is retained. A separate directed continuation uses explicit geometry corrections and render feedback and does not establish improved first-shot or general reconstruction fidelity. Broader fidelity [#456](https://github.com/ictseoyoungmin/refas/issues/456), rendering [#448](https://github.com/ictseoyoungmin/refas/issues/448) and timing/cost [#436](https://github.com/ictseoyoungmin/refas/issues/436) retain their own evidence.

## 2.3.1 — 2026-12-04

Release record [#499](https://github.com/ictseoyoungmin/refas/issues/499). Existing helper signatures, native projects, revision history and exports remain compatible.

- Remove the fixed preference for direct cage modeling from current authoring guidance. Choose native mesh edits, sculpting, curves, lattices, modifiers, section surfaces and boundary patches according to the shape controls needed ([#498](https://github.com/ictseoyoungmin/refas/issues/498)).
- Make curved-panel, camber, crown, plate and thin-shell requests discover the existing independent section-surface construction in English and Korean. Keep fitting a shell's supports distinct from shaping its outer face.
- Expand the executable curved-section example to distinguish longitudinal bow, transverse shoulders, a moving crest, returned edge and inward wall thickness. Explain why perimeter insets, broad n-gons, shading and bevels alone do not supply an authored curved face. Shape the receiving body behind the finished inner wall, check broad-face clearance between sections, and check the assembled bore after adding adjacent shells and trim.
- Retain 31 installed skill files and 35 package files. Use the versioned GitHub Release TGZ and SHA-256 sidecar; publication and actual downloaded-package installation are recorded separately. The original single-shot outputs remain frozen. A new first-build trial and a synthetic example establish only their observed scope; general source fidelity [#456](https://github.com/ictseoyoungmin/refas/issues/456), rendering [#448](https://github.com/ictseoyoungmin/refas/issues/448) and cost/timing [#436](https://github.com/ictseoyoungmin/refas/issues/436) remain open.

## 2.3.0 — 2026-12-03

Release record [#496](https://github.com/ictseoyoungmin/refas/issues/496). Existing native projects keep their revision history, command line and project format.

- Seat individual stand-offs of a raised shell on separately selected lands while retaining the authored crown, returns and UVs. The entry guides distinguish flush hatches, proud shells and flexible markings, and describe when to reopen the primary form ([#494](https://github.com/ictseoyoungmin/refas/issues/494)).

- Paint UV-bound coating wear and roughness directly into an editable Blender image. Keep deep geometry and moving parts in their authored cages ([#490](https://github.com/ictseoyoungmin/refas/issues/490)).

- Build an occluding cover and a receiving panel from the same visible lip. Use open rails for a plate or a cyclic perimeter for a recessed mouth. Both panels retain editable cross-sections, return thickness and a separate underlap. The initial articulated workflow shapes adjacent parts together before repeating detail ([#488](https://github.com/ictseoyoungmin/refas/issues/488)).

- Native save/reopen and protected-object checks now recognize exact reordering of uniquely identifiable Fast/Float Boolean evaluated surfaces. Raw indexed observations are retained. Actual geometry and corner attributes still participate in verification ([#485](https://github.com/ictseoyoungmin/refas/issues/485)).
- Prioritize directly authored cages in shape discovery. For integral features the installed guide shapes an existing folded region. Separate covers share a mating profile and articulated parts keep their pivot and clearance. Polygonal profiles can now omit division counts to retain only the authored breakpoints. Curved profiles and deliberately subdivided straight spans retain explicit density control ([#484](https://github.com/ictseoyoungmin/refas/issues/484)).

- Cut a flush removable lid and its pocket from a housing. Triangulated mating faces share the same bearing on twisted patches, including after reimport. Inspect the finished bevel and the available space behind the lid ([#492](https://github.com/ictseoyoungmin/refas/pull/492), [#493](https://github.com/ictseoyoungmin/refas/pull/493)).
- The release archive contains 31 installed skill files and 35 package files. Distribution uses the versioned GitHub Release archive with a SHA-256 sidecar. The walking-fortress comparison, publication and download verification are tracked in the release record.

## 2.2.1 — 2026-11-29

Release record: [#480](https://github.com/ictseoyoungmin/refas/issues/480).
Source, observed modeling results and public-package verification are separate.

### Curved section authoring guidance

- Replace the all-LINEAR corresponding-section example with mixed Bezier and linear spans showing broad curved shoulders, a narrow crest and an intentional return ([#478](https://github.com/ictseoyoungmin/refas/issues/478)). Explain transverse handle intent separately from interpolation through stations and retain ordinary mesh editing through native selections.
- Connect the form guide to the corrected construction example. Existing `build_sections`, sculpt, Boolean and native editing APIs remain unchanged; no new helper, required stage, installed file or project migration is introduced.
- Align package, Python and plugin identities at **2.2.1**, retaining **28 installed skill files / 32 package files**. Publication and public-download installation are verified separately from source preparation.
- Keep original-reference fidelity [#456](https://github.com/ictseoyoungmin/refas/issues/456), intermittent native-render crashes [#448](https://github.com/ictseoyoungmin/refas/issues/448) and matched timing/billing [#436](https://github.com/ictseoyoungmin/refas/issues/436) open. Guidance and a bounded modeling improvement do not establish general likeness, speed, cost or target-engine readiness.

## 2.2.0 — 2026-11-29

Release record: [#475](https://github.com/ictseoyoungmin/refas/issues/475).
Source validation, visual findings and public-archive verification are recorded separately.

### Corresponding sections and native form controls

- Add `surface_patch.build_sections` for authored LINEAR/BEZIER cross-sections with explicit station parameters and corresponding feature junctions ([#474](https://github.com/ictseoyoungmin/refas/issues/474)). Shared per-span and per-interval sampling replaces repeated rail interpolation and mesh indexing in author scripts. CUBIC uses shared Hermite derivatives along sampled rails; LINEAR retains deliberate straight spans. The original Coons patch API remains available.
- Preserve authored section rows and segment junctions as ordinary vertex selections (`section:n`, `feature:name`). The result is a connected editable mesh with no controller objects, handlers or required rebuild lifecycle. Native sculpting, mesh edits, cuts, thickness and modifiers remain available. CUBIC may overshoot; the operation does not infer reference shape, cap or weld seams, impose creases, prevent every intersection or certify resemblance.
- Add focused discovery and one construction/edit example. Retain the shorter reference-first entry from [#473](https://github.com/ictseoyoungmin/refas/pull/473), with detailed project/recovery contracts in the optional project guide. No mandatory helper sequence or new modeling-report artifact is introduced.

### Distribution and claim boundary

- Align package, Python and plugin identities at **2.2.0**, retaining **28 installed skill files / 32 package files** and the established GitHub Release TGZ/checksum channel. Existing projects require no migration; legacy runtime identity remains 1.4.2. Publication requires exact-main CI and the existing authorized manual workflow, followed by actual public-download installation verification.
- Preserve earlier rejected source-form evidence and the open original-reference acceptance in [#456](https://github.com/ictseoyoungmin/refas/issues/456). An additive construction operation and useful native editing do not establish general reconstruction quality, speed/cost superiority or final target-engine readiness. The intermittent native crash investigation [#448](https://github.com/ictseoyoungmin/refas/issues/448) and matched timing/billing evidence [#436](https://github.com/ictseoyoungmin/refas/issues/436) remain separate.

## 2.1.0 — 2026-11-28

Prepared under [#468](https://github.com/ictseoyoungmin/refas/issues/468).
Exact-main publication and public-download verification are recorded separately
from source validation.

### Native form and detail authoring

- Put whole-form construction and multiview correction before detail work. Combine native meshes, sculpting, curves, modifiers and shared boundaries as needed, and return to the larger forms when useful; no mandatory modeling method or tool sequence is introduced.
- Add optional world-space basis-cage GRAB, DRAW, INFLATE, SMOOTH and FLATTEN through `sculpt_brush`, with masks and symmetry. Add editable native Boolean difference, union and intersection through `boolean_form`, and retained path cutters through `engrave_path` ([#465](https://github.com/ictseoyoungmin/refas/issues/465), [PR #464](https://github.com/ictseoyoungmin/refas/pull/464)). These operations do not infer source geometry or certify global thickness, collisions or evaluated topology quality.
- Construct ordinary native patches from explicit straight/Bezier profiles and shared boundary vertices (#457). Join existing open chains or closed loops with verified correspondence and preserved surrounding cage data (#446, #455).
- Mount rigid details on evaluated surfaces and optionally retain native Surface Deform carriers and triangle parenting through later same-topology host edits (#443, #459). Static delivery realizes the supported rigid transform and excludes construction carriers.
- Construct editable blind recesses with sampled walls/floors (#444), fit prepared flexible layers with bounded native projection (#449), and edit local cage handles jointly with failure restoration (#451). Preserve supported Solidify → Bevel → Weighted Normal finishes during these bounded local edits (#461).
- Route task words to exact guide sections, prerequisites and source-derived signatures (#463). Six focused guides connect the optional helpers to ordinary native authoring, recovery and delivery; the new form guide covers broad shaping, cuts, engraving and unions.

### Diagnostic rendering and distribution

- Isolate per-run Blender temporary/crash output and retain failed-run evidence (#453). Render diagnostics in a scoped scene/view-layer context without changing the active window scene; restore authoring context after Python render failure ([#466](https://github.com/ictseoyoungmin/refas/issues/466), [PR #467](https://github.com/ictseoyoungmin/refas/pull/467)). The deterministic context leak is fixed; the C-level cause of the intermittent crash in #448 remains unknown.
- Align package, Python and plugin identities at **2.1.0**, with **28 installed skill files / 32 package files**. The release artifacts are `refas-2.1.0.tgz` and `refas-2.1.0.tgz.sha256`; raw user assets, renders, logs and recovery archives remain outside Git and the package. Public availability requires the existing exact-main manual publisher and downloaded-archive verification; no npm registry publication is claimed.

### Evidence and remaining limits

- Reviewed feature/render sources passed required repository and CI gates, including **967 JavaScript tests with zero skips**. The new operations passed **14 actual Blender/copied-skill tests** and **5 discovery tests**. Five actual renderer tests passed; one copied-skill selected-car render matched RGBA pixels, camera/light metadata and native source identity, while PNG container bytes differed. These source-bound results do not replace final release-preparation and exact-main publication checks.
- Fresh car and garment authoring from original references exercised native continuation, actual native/GLB reopen and renders; the garment also restored exact native bytes and reproduced identical GLB bytes. The [work status](docs/WORK_STATUS.md) records the durable evidence and asset identities. This supports the distinct #465 authoring contract, not final-art or target-engine acceptance: source fidelity remains unapproved in [#456](https://github.com/ictseoyoungmin/refas/issues/456).
- Keep #456 and the unresolved crash investigation [#448](https://github.com/ictseoyoungmin/refas/issues/448) open under [2.1.1](https://github.com/ictseoyoungmin/refas/milestone/7). Retain the original 2.1 ledger's **16 demonstrated + 4 retired / 20**, the retired Sweep proposal, all previous visual/comparison verdicts and the 2.0 ledger. [E2 #436](https://github.com/ictseoyoungmin/refas/issues/436) still lacks actual matched timing/billing evidence under 2.0.1; no general likeness, speed or cost superiority follows.

## 2.1.0-alpha.1 — Development

- Connect authoring task words to exact guide sections and concise input prerequisites, add native hinge guidance and useful empty-search help, and include executable decal revision and neutral-pose parenting examples. Keep existing guide paths, source-derived signatures and geometry support limits.
- Preserve optional native Bevel and Weighted Normal finishes during bounded local cage edits. Keep shell-pair observations at the verified Solidify prefix, restore finish visibility on failure, and include a complete panel example; final finish thickness and arbitrary modifier stacks remain outside this operation.
- Isolate Blender temporary/crash output per production run and retain failed-run evidence. Add flushed render and scene-switch boundaries to existing logs without changing rendering or revision publication; the intermittent native crash remains unresolved.
- Add optional rigid surface mounting from evaluated host geometry, an explicit selection ray/tangent and a planar contact footprint. Preserve the part shape/scale and reject infeasible sampled support gaps before moving it.
- Add editable blind recess construction from an explicit convex outline, surface frame and depth. Retain the native cutter and Boolean, observe actual walls/floor and reject infeasible sampled remaining thickness without losing the accepted feature.
- Add an optional native boundary bridge for two explicit open cage chains or closed loops, with verified correspondence, source-data preservation and staged failure recovery. Closed loops keep the declared seam phase through native edge-ring subdivision. Surface blending follows adjacent cage faces; linear joining retains deliberate creases.
- Add bounded native surface projection for prepared flexible cage layers, with first-hit, residual and displacement observations and exact modifier rollback. Retain ordinary mesh/mask and Shrinkwrap controls for later native edits.
- Add optional joint local mesh edits with hard target handles, unchanged outside cage coordinates and bounded size, shell-pair and directional obstacle observations. Conflicting proposals restore native coordinates; successful results remain ordinary editable meshes.
- Retire the unadmitted managed Sweep proposal after its comparison showed no useful net benefit. Preserve its branch and frozen observations; no installed helper is removed and retired criteria are not counted as completed.
- Expose the helper through installed discovery and focused assembly guidance. Retain the normal Blender authoring, native revision and delivery path.
- Begin 2.1.0 on `develop/v2.1.0` with garment/car feature studies. This development version is not a published release or a completed whole-asset quality claim.

## 2.0.0 — 2026-11-27

### Native production workflow

- Make the standard-library Python production entry the installed workflow. Build and revise ordinary Blender scenes, preserve references and editable native sources, inspect useful views, and restore exact recorded revisions. The npm launcher and copied skill use the same implementation.
- Keep native iteration separate from explicit GLB delivery. Support existing native/GLB inputs, selected-object protection, classic curves, lattice cages and retained Boolean/Shrinkwrap construction meshes within their documented preservation and export limits.
- Provide fixed-view coverage observations and optional surface binding, thickness grading and focused authoring discovery. These helpers remain optional; they do not grant visual, physical or game-readiness approval.
- Keep the 1.x runtime and its certification contracts available only in the repository. Explicit import preserves selected source bytes and reports lost scope without inheriting old certificates or rebuilding absent authoring history.

### Verified distribution and publication

- Align package, Python and both plugin identities at 2.0.0. Ship only the existing 19 skill files and 23 total package files; exclude user models, rendered media, raw logs, recovery archives and legacy runtime code.
- Publish the tested installation `.tgz` and SHA-256 file as GitHub Release assets after exact-current-main, manual `PUBLISH` and the required full CI checks. Verify matching existing assets without replacing them; conflicting content or source identity fails. This does not publish to the npm registry.
- Integrate the previously reviewed production foundation and later improvements through separate source-budget-compliant PRs #435 and #399, preserving the existing limits, historical evidence and recovery points.

### Evidence and limits

- Selected garment use is accepted only on the identified original character and declared 97-frame clip with the predeclared consumer profile. The separate articulated arm retains its declared 121-frame reach/partial-grip scope. Native/export identity, local editing and exact recovery remain distinct from finished-art approval.
- The frozen no-skill/1.x/2.0 continuation comparison remains visually tied, with its failed garment checks, arm diagnostic failure and missing evaluation retained. Later asset repairs do not replace those results.
- Comparable first-useful-edit time and actual model/tool billing remain open in #436. No general quality, speed, cost, GPU-performance, universal fitting, continuous collision or physical-retention claim follows from this release.

## 2.0.0-alpha.1 — Unreleased

### Direct GLB authoring input

- Accept a self-contained GLB through `run --input-glb` as the complete starting scene for an ordinary Blender edit. Preserve its captured bytes, protect selected imported objects before applying the script, and keep native iteration as the CLI default.
- Make explicit native and GLB inputs mutually exclusive; omit both to continue the saved native. Retain existing Python positional/default behavior, explicit delivery and revision recovery without a new module or report format.
- Lead existing-asset guidance with direct GLB/native editing and keep saved 1.x adoption conditional. Document embedded-resource requirements and the authoring data a GLB cannot recover; update the skill relationship and removal map for the shared input check.

### Current skill and documentation navigation

- Rename the current asset-capture adapter to `asset_import.py` and remove general 1.x implementation history from the installed entry. Keep the explicit `import-v1` command and stored provenance contracts unchanged.
- Move earlier architecture, capability and release documents to the [1.x archive](docs/archive/v1/README.md), with a [current documentation index](docs/README.md) and separate release criteria. Preserve existing 2.0 evidence and recovery records.
- Report exact one-for-one Markdown documentation relocations separately in source-budget checks. Keep byte/file limits and all payload, binary and path checks; modified documents and copies retain their full charge.

### Summary-first topology queries

- Return complete topology counts without detail samples from CLI `inspect --topology`. Use `--topology-details` to request the previous bounded samples; omitted locations retain honest counts/truncation and an explicit output-mode marker.
- Preserve existing Python and worker detail defaults, positional calls, source integrity and temporary-query cleanup. Keep the observation helper's public behavior unchanged.
- Document the active skill's actual calls, guidance links, optional authoring APIs and removal impact in a repository-only component map, maintained with feature changes and included in development reports.

### Focused continuous integration

- Validate regular changes on Node 22 and 24, keeping release preflight aligned with those job names. Retain the existing runtime compatibility declaration and explicit release authorization.
- Run archived renderer Numba/JIT checks on main or explicitly requested full-QA pushes and in the manual/weekly deep workflow. Keep complete JavaScript, Production, source-artifact and product-boundary checks in regular CI, and remove the instruction audit already included by the product-boundary audit.

### Editable native curves

- Keep classic Blender Bezier, POLY and NURBS curves editable through native save/reopen, rendering and object protection. Record curve controls, settings, shape keys and materials; temporary inspection observes their evaluated surface without converting the source.
- Require matching viewport/render curve resolution. Retain the existing exclusions for hidden geometry, text, surfaces, modern hair curves and instances.
- Keep delivery mesh-only with an explicit refusal for unconverted curves. Document recoverable, author-selected conversion and deliberate baking or reconstruction of required motion; current-frame conversion does not preserve curve geometry animation.

### Standalone native inspection

- Let public `inspect` read either the selected project revision or an explicit `--input-blend` without creating a project or copying the model. Reuse temporary object/frame/topology queries and unchanged-source hash checks; standalone reads have no revision or reference-freshness claim.
- Reject ambiguous source selection and project-only guards on standalone files. Exercise the copied installed skill outside the repository, including actual animated readback, exact-name failure and temporary-file cleanup.

### Explicit surface attachments

- Add an opt-in Python authoring helper that follows an explicitly selected triangle and barycentric anchor with a rigid section frame. It preserves section dimensions during nonlinear host deformation without a new CLI, scene handler or report format.
- Reject changed oriented topology, invalid anchors and nonfinite or degenerate geometry. Keep surface choice, skin-space conversion, neighboring-section continuity and actual clearance in the authoring/review workflow; the helper does not grant whole-asset acceptance.

### Native iteration and bounded artifacts

- Default public `run` to a native save/reopen with one hero preview; `--outputs delivery` and the new `deliver` command explicitly produce GLB. Existing Python callers and old worker jobs retain their delivery default.
- Add temporary object/frame `inspect` queries, optional bounded topology observations, exporter capability preflight, and exact-name protection for recorded object/material state at the starting frame. These observations do not grant visual or game-readiness acceptance.
- Move successful staged inputs and outputs into their revision once, retain only compact run metadata by default, and make raw success diagnostics opt-in. Add storage accounting and preview-first compaction of byte-identical historical run copies while preserving checkpoints, sources and failed runs.
- Keep agent output focused on the selected deliverable and necessary views. Enforce a source-only change budget in Git and CI; unchanged historical evidence remains preserved, while new models, media, raw arrays/logs and recovery archives stay outside commits.

### Actual-use scope, topology and animated delivery

- Preserve sub-0.1 mm animation channels and all positive skin influences in GLB. Guard the installed exporter cutoff structurally, scope the temporary change to one export, and restore on exceptions. Actual 80 µm motion and tiny fifth-influence controls retain the original failures and verify the correction.
- Replace task-observer BVH overlap candidate filtering with conservative float64 AABB enumeration and batched SAT. Add coplanar, randomized scalar parity and exhaustive candidate-recall controls; retain final garment acceptance as open while remaining inter-part contacts are repaired.

- Add the task-local evaluated-triangle freeze and exact native/corner/edge preservation checks. Repair five source-derived trim connections without changing vertex, shape-key or skin data; record full 97-frame intermediate verification while leaving final garment acceptance open.

- Expand the user-authorized plan with six fixed criteria for comparable source/mesh/use evaluations, real character wearing, connected mechanical motion, deliberate retopology and budgeted optimization. Preserve the original 31-item meanings and all historical checkpoints; checklist v2 begins at 28/37 (76%).
- Add focused topology guidance and a read-only Blender mesh/anchor observation helper. Keep intention, whole-scene intersections, visual likeness and use acceptance separate from raw topology counts.
- Bound dense object/bone and shape-key animation inventory by hashing every recorded key, handle, easing value, sample and modifier per curve, retaining counts and playback properties. Native and exported files keep the actual animation. Preserve the existing manifest-size limit and detect interior key and NLA playback changes.
- Disable importer-created bone display shapes instead of counting them as delivered geometry. Preserve real meshes with the same names, and match native frame rate and subframe during GLB verification.
- Add source-derived garment/arm authoring examples and a separate Godot GLB playback observer. Actual candidate findings, failed attempts and acceptance decisions are recorded in the [usable-assets protocol and evidence](docs/development/evidence/usable-assets/PROTOCOL.md).

### Production-only distribution and explicit legacy import

- Move the retained 1.x runtime, contract graph, templates and historical guides to repository-only `legacy/v1/`. The active skill contains the production entry, directly used Python modules and focused guides; old schemas and comparison tooling are not installed.
- Coordinate package, production runtime and plugin metadata at the development identity `2.0.0-alpha.1`. Point the npm `refas` command to the same Python CLI as the copied skill. Check the actual archive against an exact file list and reject undeclared legacy additions. No tag, package or stable release is published by this change.
- Add explicit selected-asset `import-v1` from an archived 1.x checkpoint. Preserve exact asset/source/provenance inputs, leave the old project untouched, create fresh native/GLB/render output and start with unevaluated visual and target readiness. Legacy certificates and full project history are not imported as production approval.
- Add a repository-only same-GLB renderer experiment with recorded cameras, materials, normal precision and light-direction controls. Keep renderer differences separate from modeling or source-likeness judgments.

### Native production workflow

- Rewrite the installed skill's default route around normal Blender Python authoring, actual render review, focused edits, and recoverable native projects.
- Add the Python production CLI with environment checks, reference capture, current-scene edits, integrity verification, and restore. Each committed revision retains the native scene, GLB, script inputs, rendered views, and file identities.
- Publish revisions only after execution and artifact checks. Preserve failed runs, reject stale edits, and restore a known intact bundle without requiring a damaged current payload to pass verification.
- Add an original headset creation/local-edit example, actual Blender integration checks, and independent production CI. See [the implementation plan](docs/development/refas-2-plan.md) and [verification status](docs/WORK_STATUS.md).

### First original-reference pilot and review controls

- Add the user-supplied uniform-jacket sheet, explicit dimension ambiguities, a common construction/local-edit task, fixed-snapshot no-skill/1.x/2.0 trial records, and independent anonymous visual review. The initial review favors the no-skill prototype; all three remain visually unaccepted.
- Preserve a separate informed 2.0 follow-up that joins actual body/sleeve boundaries and seats shoulder tabs. Add portable construction scripts and a public-CLI reproduction with a 6-to-7 cm cuff edit and exact restore.
- Add `--review-spec` for captured orthographic cameras, fixed lighting and optional source-region provenance. Fixed observations remain explicitly unregistered.
- Reject unsupported geometry during native inspection and reject object instances that could render outside the inventoried scope. Retain the initial incomplete curve-omitting observations as rejected evidence; use complete realized observation copies for the actual comparison.

### Explicit reference adoption and coherent recovery

- Add `references` with a required sequence lease, immutable source copies and exact no-op handling for identical content sets. Retain all model history and report reference evidence as current, stale or absent separately from recorded-file integrity.
- Pin status, verification, edit inputs and restore targets to one project snapshot. Fix a concurrent-read bug that could combine an older head with newer observation/input paths, including first-publication races.
- Verify historical source copies, retain active references during exact restore, and allow `run`/`restore` to guard the expected project sequence. A reference change invalidates an in-flight candidate even when the native head does not change.
- Add a public-CLI input-adoption example and actual Blender regression, and track Notion design progress with a fixed 31-criterion acceptance checklist. Progress is independent of visual acceptance, CLOSED tasks and release status.

### Source identity and major prototype construction

- Continue the selected uniform jacket with chest-seated lapels, collar roll, cloth shaping, dark straps and a coherent shield/linked-chain/pendant assembly. Preserve the continuous body cage and shared armholes; exercise the 1 cm cuff change and exact 18-file selected payload recovery.
- Continue the selected AURIX arm with nested armor, exposed actuators, a recessed service compartment and differentiated palm/finger shells. Retain original pivots and hierarchy; exercise the 3 mm cover change, sampled articulation and exact 19-file selected payload recovery.
- Add timed example runners, independent baseline/native/GLB inspectors and packaging guards. Retain failed attempts, rejected candidates, actual fixed-condition comparisons, literal prompts and isolated visual review. Both selected results meet the declared source-specific prototype criterion; finished-art and engine readiness remain unapproved.
- Advance the unchanged 31-item plan from 27/31 (87%) to 28/31 (90%) by demonstrating K4. Comparable time/cost, main merge and formal publication remain open. Active production runtime, skill and package bytes are unchanged by these example refinements.

### Compatibility and scope

- Reject evaluated Geometry Nodes instances until they are realized, and reject mesh modifiers whose viewport/render visibility or subdivision levels differ. Inspect and edit now fail before publishing incomplete native/GLB/render bundles; actual Blender regressions retain the failing-before and passing-after cases.
- Add informed jacket collar/lapel and AURIX socket/forearm/palm refinements, fixed native/GLB observations, local cuff/cover edits, exact restoration and portable replay examples. Retain rejected intermediates, literal dispatched prompts and separate anonymous visual judgments.
- Make repeated example readbacks use revision-scoped observation projects, preserving previous observations when a selected revision is revisited.

- Keep the 1.x runtime, project formats and source-bound certification behavior in the repository-only legacy implementation. The production integrity command does not issue a 1.x certificate.
- Retain the preserved 1.4.2 development rollback branch and historical release evidence. The 2.0 alpha metadata cutover is separate from main merge and publication.
- Demonstration assets establish execution and local-edit behavior. Reference-image reconstruction quality, complete rig behavior, and target-engine readiness remain separate acceptance work.

## 1.4.2 — 2026-10-16

### Agent-guidance economy
- Shorten the routinely read SKILL / INDEX / workflow guidance by about 42% compared with 1.4.1. Keep all existing installed-skill leaves, discoverable public templates, eleven runtime capability owners and exact gate authority; selectively load detailed physical contracts when relevant.
- Retain production-first whole-object construction and an explicit distinction between GLB integrity, generic audit, registered original-source comparison and strict final handoff.

### Diagnostic presentation and safe publication
- Label portable hero as registration-unverified until real source-to-camera evidence exists; a shared camera/frame digest is not proof of registration.
- Provide presentation-only low-surface-information warnings for near-flat neutral-clay or normal frames, and possible hero border clipping warnings. These are prompts to inspect better evidence, never new PASS/FAIL gates or shape errors.
- Disable the consumed v1.4.1 automatic release authorization path. Only explicit main-branch manual `PUBLISH` with an exact SHA and all seventeen full QA steps can issue a new release; preserve the trigger shape for compatibility.

### Limits
- This patch does not prove improvement in source-photo resemblance, repair automation, 3D authoring quality or agent task completion. F01/F02 editable Blender construction and owner-local finding-to-repair execution remain the 1.5.0 workstream.
- Renderer algorithms, standard final evidence, SHA/checkpoint recovery and source-bound certifying authority remain unchanged.

## 1.4.1 — 2026-10-16

### Stability and correctness
- Include transitive GLB decoder and CPU feature-policy SHA-256 fingerprints in the shared Visibility Buffer cache key. After decoder/policy changes the same input GLB and frame cannot reuse stale winner/depth cache arrays; adversarial key and tamper regressions run in the regular CPU CI suite.
- Add process-tree sampled RSS and process-group deadline termination to the opt-in external Blender Cycles worker on Linux, with bounded diagnostic logs and explicit guard/observed RSS fields. Sampled `/proc` monitoring is **not** a kernel hard memory cap and can overshoot between polls; require a cgroup/container hard limit for strict memory isolation.
- Document the historical v1 near-plane crossing-triangle omission without changing its raster bytes, evidence digests, report schemas, or source-bound certification authority.

### Agent workflow and publication maintenance
- Reduce duplicate rendering instructions in the installed skill while retaining canonical instruction/template graph reachability and the eight-view source-grounded evidence requirements.
- Archive the actual v1.4.0 release/full-QA record; distinguish obsolete design-only proposals from shipped scoped capabilities and remove consumed one-time v1.4.0 automatic publication path from new development. Keep exact-main-SHA/manual `PUBLISH` and all 17 gated full-QA steps.
- Connect `develop/v1.4.1` to Node 20/22/24 and explicit `[full-qa]` CI plus the manual/weekly deep QA routing. Add isolated one-runner before/after performance comparison to `v1.4.0` with matching GLB/frame SHA, 3 repeats and exact output parity. This is measurement evidence, **not** a generic speedup claim.
- Preserve the public CLI, compatible v1.2.1 saved projects, and scoped preview-only PBR v2. The independent original-photo resemblance and F01 editable-model flagship remain future work.


## 1.4.0 — 2026-10-16

### Renderer architecture and execution
- Reworked the opt-in CPU rendering path for shared visibility buffers, tile/compiled-kernel acceleration, reusable passes, bounded budgets and exact-source provenance. Dense, microtriangle and warm-repeat diagnostics distinguish correctness from measured throughput.
- Added separately scoped PBR v2 material/texture/mip previews, including perspective-correct glTF `COLOR_0` where supported and typed refusal for unsupported appearance features. The historical v1 rendering contracts remain intact.
- Introduced an independent Blender Cycles adapter and explicit private original-source review. Actual unchanged Monster Bed (901,664 source triangles; 512,000 fur COLOR_0 triangles) completed 160/384px Cycles and CPU-v2 diagnostic renders.
- Versioned the E2 acceptance camera to a new **unregistered diagnostic frame** because the historical provisional-frame bytes were unavailable. This is not a replay of the old camera SHA.

### Release verification and boundaries
- Wire E2/v2 fail-closed reviewer syntax and adversarial contract checks into normal CI; preserve private original asset bytes outside the repository and public workflow artifacts.
- Keep installed-skill, CLI and project compatibility, pinned source evidence, and independently scoped claims unchanged.
- No source-photo-registered resemblance certificate, generalized engine-to-engine material equivalence, calibrated physics or complete glTF PBR coverage is claimed. The R14-06F photo-registered multiview and broader source-fidelity work remain deferred.

## 1.3.0 — 2026-10-14

### Changed
- Reorganized installed modeling guidance around whole-object construction, repeated geometry, and multiview iteration.
- Added requested ROI/source/ZIP image analyses, evidence-utility records, and historical observation snapshot retention.
- Added selective PBR previews, reusable render caches, review boards, and rollback on ordinary publication errors.
- Preserved the v1.2.1 `evidence --image` command through a compatibility adapter; new workflows use `--spec` and `--assess`.
- Updated CLI, skill and plugin metadata to 1.3.0; revised release checks and manual publication controls.

## 1.2.1 — 2026-10-12

An agent workflow interface release for the existing reference-driven 3D construction runtime. It **does not** introduce new verification algorithms or claim independently validated original-photo resemblance. All existing fail-closed source-bound admission rules remain intact.

### Agent-facing workflow and diagnosis

- Added `refas next --root DIR`: read-only JSON guidance backed by the existing trusted `resumeProject` state machine, with the relevant capability, scope, next action and discoverable CLI contract.
- Added `refas diagnose --root DIR [--asset FILE | --finding FILE]`: read-only assembly of existing source-bound QA results or an existing typed finding route; each blocking check retains its owner, status, reason, SHA-bound evidence and suggested follow-up. No synthetic owner or auto-rollback.
- Added `refas validate --root DIR --asset FILE`: canonical source-bound QA coverage with a unified agent diagnosis. Returns exit code 2 while coverage is `BLOCKED`; an invalid input still exits 1.
- Retained `refas resume`, `verify`, `certify`, `report-finding`, Host events and handoff commands and their original authority. Added actual CLI regression for read-only state, failure preservation, exact report digest and profile/argument errors.

### Construction and release boundary

- Existing construction, camera, registered render, GLB and source-region contradiction validators remain unchanged.
- Strict source-bound release handoff still refuses to authorize likeness when independent original-photo semantic provenance is absent. A general checkpoint/certificate or a `draft-transfer` receipt is **not** a positive source-fidelity authorization.
- #271, #272 and #265 remain open as deferred source-fidelity work. Their absence is disclosed, not silently marked as PASS; full real-photo success/negative benchmark remains future work.
- Production-oriented follow-up (flagship geometry construction, editable agent geometry kit, character/mechanical/material tracks) is recorded in the [archived roadmap](https://github.com/ictseoyoungmin/refas/blob/285413169bf8fd5aeb666061ff6a113ef364f6f3/docs/archive/v1/development/foundry-production-roadmap.md).

## 1.2.0 — 2026-10-09

Integrates the reviewed v1.2.0 construction, structural-plausibility, appearance, and benchmark-instrumentation slices from `develop/v1.2.0`. This is a capability release, **not a verified claim that external agent outputs are uniformly faithful to their input photos**.

### Geometry construction and spatial plausibility

- Added attested external construction authority with provenance and replay, including externally modeled assets without promoting unsupported observations (#244).
- Added deterministic subdivision-cage organic modeling with crease controls, candidate geometry binding, and manifold integrity checks (#245).
- Added bilateral paired-part constraints and root anchoring/static support checks to reduce mirrored-part asymmetry and unsupported assemblies (#251, #252).
- Added competing neutral-clay blockout hypotheses and quarantined topology/mesh/generated-view priors with strict observed/inferred/engineered authority (#246, #247).

### Appearance and measurement

- Added deterministic UV mapping, embedded PNG base-color textures and exact digest-bound texture sampling by the portable renderer (#248).
- Added observation-only time-to-first-neutral-clay-multiview instrumentation (#249).
- Added exact-checkout cross-model benchmark runner and validity hardening: independent reference digests, 3-class × 2-worker × 2-prompt matrix planning, canonical 8-view/byte integrity, worker-isolated outputs and runner-derived timing/reopen observations (PR #262, #263).

### Known limits and follow-up

- **#250 remains OPEN**: the real v1.1.1 external worker-model matrix and direct manual render/evidence review were not executed. Runner/mock/CI success is not evidence that independent models reconstruct equally well.
- **#235 remains OPEN**: independent external fresh-worker adversarial QA has not been accepted.
- A user-provided bicycle reconstruction QA review found valid/renderable GLB output without the mandatory source-bound, contact, relational, and final visual-certification chain. The diagnostic is explicitly `PROTOTYPE_NOT_CERTIFIED`, and its manually labeled semantic-layout test is not an autonomous source-recognition gate. The source photo/GLB are not included in this public release; redistribution permission was not established.
- v1.2.1 is reserved for fail-closed QA coverage, real geometry support/attachment audit, source-to-asset semantic relations, and adversarial regression before strengthening external-quality claims.

## 1.1.1 — 2026-09-24

Promotes the post-1.1 hardening line (`rc/post-1.1`) to stable `main`. Public `.../v1` contract namespaces are unchanged and existing 1.0.0–1.1.0 artifacts remain valid.

### Spatial volume closure (VC00–VC08)

- Locked volume-closure regression fixtures (VC00): a planar/billboard surrogate and a degenerate volume must fail, while a genuinely volumetric surrogate and an intentionally thin panel must not.
- Derived candidate-bound spatial closure evidence directly from exact GLB bytes with bounds-checked accessor/bufferView reads (VC01).
- Froze spatial role expectations (`volumetric`, `thin-shell`, intentionally planar) before candidate evaluation so a worker cannot relabel a collapsed volume as thin after seeing a failure (VC02).
- Added a role-aware, multi-signal planar-collapse classifier that rejects role overrides and uses no asset-specific thresholds or single-view IoU (VC03).
- Enforced a whole-before-parts volume barrier in checkpoint admission, resume audit, and readiness (VC04), and derived the protected spatial gate from trusted runtime authority instead of caller-authored status (VC05).
- Required exact final-candidate spatial continuity (VC06) and bound it into final certification, including certified-lineage replay on resume (VC07).
- Added an installed-skill-only adversarial dogfood (`npm run dogfood:adversarial`, VC08) covering billboard shortcuts, post-failure thin-shell relabeling, forged PASS/authority, stale evidence reuse, sibling-lineage leakage, HERO-only fitting with formal multiview, and volumetric/thin positives.

### Metric and resemblance authority (R00–R04)

- Reopened orchestration so correspondence, resemblance, spatial coherence, and physical readiness are independent obligations; a passing correspondence ledger no longer substitutes for resemblance.
- Retired single-view IoU from decisions: it is forbidden below two independently source-backed registered views and never acts as a fit objective, ranking metric, or resemblance proof; residual injection paths are closed.
- Gated identity-bearing geometry through a construction vocabulary, added source-bound perceptual signatures for resemblance evidence, and added a neutral-clay early resemblance barrier.
- Added canonical final-candidate authority: candidate transition and lineage-proof schemas, final resemblance closure, candidate digest continuity across checkpoints, and runtime-authoritative checkpoint gate verdicts bound to the selected parent lineage.

### Public discovery and distribution

- Added installable multi-agent plugin manifests (Claude, Codex, generic) with a distribution verifier.
- Added namespaced instruction discovery (`refas describe <capability>`), instruction-graph public interface metadata, and aligned public capability templates and contracts.
- Added a fresh-worker public-contract dogfood that runs the canonical chain from an installed skill copy with guarded filesystem, module, and process surfaces, plus a discovery-closure verifier for copied installed-skill authority.
- Removed hidden-geometry instruction bias from agent-facing references.

### Repository

- Pinned text checkouts to LF and kept the isolated fresh worker able to import user-site Python renderer dependencies, so local `npm test` matches CI.
- Advanced package, runtime, plugin, new project state, and new whole-object certificate identity to 1.1.1.

### Known limitations

- The deterministic VC08 adversarial matrix passes, but independent external fresh-model runs gave mixed results depending on image and prompt. That evaluation is deferred to 1.2.0 (#235) and is not claimed by this release.

## 1.1.0 — 2026-09-17

### Native physical semantics

- Added stable semantic identities for assembly modules, attachment interfaces, physical parts, rigid links, virtual joints, mechanisms, transmissions, actuators, controllers, and runtime endpoints without collapsing identity into backend order or indices.
- Added assembly-owned rigid-body dynamics, collision semantics, articulation graphs, mechanism graphs, explicit q/dq/effort transmission mappings, actuator capabilities, controller profiles, and optional runtime bindings.
- Preserved RefAs truth separation: physical construction may be `observed`, `inferred`, `engineered`, `unknown`, or `forbidden`; unobserved values are not fabricated and engineered values do not become source facts.
- Added digest-bound physical asset bundles so reusable child modules and exact physical component closures can be composed without rewriting their semantic identity.

### Representation closure and readiness claims

- Added representation-capacity preflight, one-way export adapters, backend-independent normalization, and cross-representation validation over canonical physical semantics.
- Added semantic outcomes `EQUIVALENT`, `LOSSY`, `DRIFT`, `UNRESOLVED`, and `INVALID`, with quaternion sign/order, unit conversion, and equivalent frame conventions normalized before comparison.
- Added exact field-scoped divergence authorization. A backend-specific override may become `DECLARED_DIVERGENCE` only when the current P14 drift and exact engineered authority validate live; canonical construction state remains unchanged.
- Added scoped `articulated-ready`, `simulation-ready`, `control-ready`, and `runtime-ready` evidence. Physical readiness uses typed live P10–P15 preflight before the generic certification engine and cannot be authorized through the public generic path alone.
- Kept higher-level control/runtime edits downstream-scoped so they do not retroactively invalidate unrelated lower physical readiness or visual reconstruction truth.

### Integrated closure and hardening

- Added the P17 integrated physical fixture: a coupled parallel 2-DOF assembly composed from reusable modules with fixed interfaces, virtual joints, dynamics, collision proxies, a nonlinear transmission, actuation, control, and runtime binding.
- Proved independent backend projections normalize without false drift for quaternion sign/component order, translation units, and equivalent Euler convention/order.
- Proved the end-to-end deliberate-drift path `P14 DRIFT → live P15 DECLARED_DIVERGENCE → P16 runtime-ready → certification`, including stale/substituted authority rejection and deterministic closure evidence.
- Included the separately hardened runtime calibration/binding path so runtime configuration remains deployment state rather than semantic identity.

### Compatibility and release boundary

- Advanced package, runtime, new project state, and new whole-object certificate identity to 1.1.0 while public `.../v1` contract namespaces remain stable.
- Public v1 project-state and certificate schemas continue accepting existing 1.0.0–1.0.4 artifacts; no in-place migration is required merely because the package minor version advances.
- Strengthened repository and release audits so the physical runtime, public schemas, routed physical contract references, and P17 integration regression are required release evidence and required npm-package contents where applicable.
- RefAs 1.1.0 can express and certify evidence-backed physical readiness; it does not manufacture observed manufacturer truth or calibrated real-world mass, inertia, collision, actuator, controller, or runtime values when supporting evidence is absent.

## 1.0.4 — 2026-09-15

### Host integration facade

- Added stable `refas.host-session/v1` identity/status projection without creating a second reconstruction state machine.
- Added durable monotonic `refas.host-event/v1` replay with exact artifact references and parent-owned worker lifecycle events.
- Added `refas.host-operation/v1` pause/resume/cancel semantics with one mutating project owner, safe restart recovery, and existing bounded-edit rollback authority for cancellation.
- Added digest-bound `refas.host-review-bundle/v1` presentation envelopes over exact checkpoint/source/candidate/review evidence without duplicating visual-review authority.
- Added `refas.artifact-handoff/v1` for exact current GLB transfer identity bound to checkpoint, candidate transaction, and existing certification state.
- Added `refas.worker-request/v1` / `refas.worker-response/v1` child-process framing with one-object stdout protocol, diagnostics-only stderr, parent verification of output bytes, and distinct pause/cancel/timeout/failure behavior.

### Host hardening and distribution

- Added `references/host-integration.md` as a conditional control-plane leaf; ordinary reconstruction and certification do not depend on host integration.
- Added the `refas-host` companion CLI for host open/status, durable event replay/JSONL polling, review bundles, artifact handoff/currentness, and worker wire validation while keeping the reconstruction-oriented `refas` CLI unchanged.
- Hardened host-session initialization so a pristine zero-sequence state left by a process loss repairs exactly one `session-opened` event on reopen without rewriting existing history.
- Advanced package/runtime/project-state/certificate compatibility to 1.0.4 while retaining the existing public v1 contract namespaces.
- Release publication remains a separate protected boundary: this release-hardening change does not itself create an npm publication, Git tag, or GitHub Release.

## 1.0.3 — 2026-09-11

- Added `references/GRAPH.json`, a machine-readable semantic instruction DAG covering all installed-skill reference leaves, owners, prerequisites, conditional dependencies, authority, closure effects, finding ownership, and real-source certification prerequisites.
- Added an installed-skill semantic graph verifier with isolated-copy regression, DAG/owner validation, exact runtime finding-owner alignment, real-source certification-floor checks, and rejection of ambiguous bare sibling Markdown routes.
- Split new camera findings into `camera-hypothesis-mismatch` owned by `spatial-hypotheses` and `render-camera-integrity` owned by `rendering`; retained `camera-mismatch` only as deprecated runtime compatibility.
- Made `refas.certification-relational-evidence/v1` an explicit mandatory real-source final-certification authority floor in the agent instruction path.
- Preserved the `skills/refas/` installation boundary: semantic graph, contracts, verifier, scripts, assets, and Python dependency manifest remain self-contained.

## 1.0.2 — 2026-09-10

### Relational structure and inference authority

- Added `refas.relational-structure/v1` for domain-neutral distance ratios, alignments, ordering, plane chains, volume ratios, explicit dependencies, and whole-system versus local importance.
- Added `refas.semantic-authority-set/v1` with `observed`, `inferred`, `engineered`, `unknown`, and `forbidden` authority classes. `unknown` and unobserved no longer imply forbidden; inferred or engineered construction remains distinct from source truth.
- Added exact authority coverage validation so whole-system relations cannot silently lose their semantic basis or be rebound to another relation graph.
- Added `refas.whole-system-relational-barrier/v1` before lower-scope geometry hardening. Macro/identity relations require current passing evidence and positive construction authority; local detail and numeric visual scores cannot substitute.

### Relation-aware fitting

- Added `refas.relational-discrepancy/v1`, bound to one exact candidate SHA-256 and one exact embedded relational graph.
- Added deterministic evaluation for distance/volume ratios, alignments, ordering, and plane-chain obligations while preserving missing measurements as unresolved rather than inventing a pass.
- Integrated relational eligibility into parameter fitting as a hard candidate-admission barrier beside objective protection and structural eligibility. A lower visual or perceptual loss cannot select a candidate whose required whole-system relations fail or remain unresolved.
- Kept relational residuals diagnostic: they are not weighted penalties that can be traded against unrelated visual gains and cannot pass visual-review authority.

### Certification closure

- Added `refas.certification-relational-evidence/v1` to seal the exact candidate together with the exact bytes and logical digests of the relational structure, semantic authority set, whole-system barrier, and candidate-bound relational discrepancy.
- Real-source whole-object certification now requires a mandatory `whole-system-relational-fidelity` claim in addition to the existing visual/source-fidelity evidence chain.
- The relational closure revalidates authority coverage, source identity, whole scope, passing barrier/discrepancy state, and exact barrier-check reproduction from candidate-bound discrepancy evidence.
- Candidate/evidence substitution, relational replay across candidates, freshly re-signed relational artifacts, and custom certification policies that delete or weaken the mandatory relational claim fail closed.
- Whole-object certificates and audits bind the resulting relational certification digest. Contract-fixture acquisition classes retain patch-compatible synthetic certification behavior.

### Release and compatibility boundary

- New project state and whole-object certificates identify runtime 1.0.2; public v1 schemas continue accepting 1.0.0 and 1.0.1 artifacts.
- The release audit now treats relational structure, inference authority, relational discrepancy, the whole-system barrier, and relational certification closure as required distributable Core contracts.
- Robotics-specific actuator, collider, mass/inertia, MJCF/URDF, calibrated simulation, and manufacturer-internal mechanism claims remain outside Core. Domain packs may add those semantics later without changing the general authority model.

### Known limits

RefAs 1.0.2 can justify hidden construction as `inferred` or `engineered` when typed evidence, priors, specifications, or functional/downstream requirements support it. That permission does not identify unseen manufacturer truth. Ambiguous single-view orientation, absolute scale, material composition, and simulation-ready physical calibration still require additional evidence. See [the archived limitations](docs/archive/v1/known-limitations.md).

## 1.0.1 — 2026-09-06

### Orientation correctness

- Added `refas.orientation-evidence-set/v1` so projected primary direction, camera-relative facing, visible-plane cues, near-side evidence and generic twist remain explicit without inventing Euler angles.
- Added full right-handed local-frame resolution that fails closed when a primary axis leaves roll underdetermined, plus explicit parent-frame inheritance and deterministic parent-child frame propagation.
- Added `refas.orientation-discrepancy/v1` so equal endpoints or primary axes cannot hide a wrong terminal facing, lateral orientation or twist.
- Added assembly-owned `refas.orientation-pose-fit/v1` responsible-chain fitting so terminal orientation findings can reopen a bounded parent→child chain rather than rotating only the terminal part.
- Expanded bounded chain search with coordinated and mixed-sign parent/child corrections while preserving parent-local transforms, immutable mesh/accessor bytes and structural eligibility as a hard barrier.

### Evidence and adversarial hardening

- Orientation fitting now derives `orientation-loss` only from a validated discrepancy artifact bound to the exact candidate GLB, source digest and orientation-evidence digest; unbound caller scores cannot rank candidates.
- Revalidation recomputes parameter-to-edit bindings, discrepancy provenance, derived loss, eligibility, selected trial and improvement/status so freshly re-signed report tampering fails closed.
- Full-frame residuals remain bounded when primary axes differ substantially instead of crashing on an undefined twist projection.
- Fixed node-local pose binding parsing so `assembly.node.<id>.rotation.<axis>` cannot greedily absorb `.rotation` into a dotted node identifier.
- Added general adversarial regressions for palm, foot, tool and keyed-gear facing, mixed-sign parent-child correction, wrong-candidate discrepancy evidence and re-signed selection/score tampering.

### Core and compatibility boundary

- Kept general Core orientation vocabulary asset-class neutral; anatomy-specific pronation/supination and robotics-specific actuator, collider, mass/inertia, MJCF/URDF and simulation semantics are not introduced by this patch.
- New project state and whole-object certificates identify runtime 1.0.1 while the public v1 schemas continue accepting 1.0.0 artifacts for patch-release compatibility.
- Release audit now requires the orientation runtime, schemas and regressions to remain present in the distributable product boundary.

### Known limits

RefAs 1.0.1 can preserve and fit full orientation only when evidence or an explicit parent-frame relation constrains it. Genuinely ambiguous single-view roll remains ambiguous. Engineering authority for unseen mechanisms and calibrated simulation-ready physical truth remain outside this patch release. See [the archived limitations](docs/archive/v1/known-limitations.md).

## 1.0.0 — 2026-09-05

### Reconstruction and evidence

- Established the semantic eleven-capability reconstruction and ownership graph.
- Added whole-to-feature hierarchy, source-authoritative observation, explicit ambiguity, and competing spatial-hypothesis contracts.
- Added attested reference registration, projection-aware reconstruction, shared-boundary surface topology, coherent hard-surface geometry, and immutable child composition.
- Added deterministic watertight mesh construction, embedded GLB inspection, actual multiview rendering, registered source/render comparison, and deterministic discrepancy evidence.
- Added evidence-bound joint geometry parameter fitting plus owner-local camera, pose, appearance, and lighting fitting while keeping metrics limited to diagnosis and candidate ranking rather than gate authority.
- Added deterministic independent Cook–Torrance PBR evidence and an external-renderer report boundary for Blender, Three.js, Filament, glTF Sample Viewer, VTK, and equivalent backends.
- Removed a global triangle-quality ceiling in favor of bounded tile rasterization, memory preflight, staged publication, explicit timeouts, and optional project-local caps.

### Recovery and structural integrity

- Added content-addressed checkpoints, exact-byte restore, bounded edit decisions, typed finding ownership, transitive invalidation, safe resume routing, and repository audit.
- Added attachment semantics, logical fusion, surface anchors, rigid/surface follow, multi-anchor solving, bounded articulation, supported clearance, graph-wide propagation, realized contact/support evidence, and controlled physical-fusion provenance.

### Certification authority

- Added sealed candidate provenance transactions that bind one exact candidate, checkpoint, evidence DAG, dependencies, and declared obligations.
- Added claim-driven certification policies with explicit per-claim evidence role/schema obligations and reproducible per-claim authorization decisions.
- Bound whole-object certificates to the exact candidate transaction, policy, claim decision, visual review, registered comparison, and independent PBR evidence required by the active claim set.
- Added adversarial hardening against candidate/evidence substitution, stale checkpoint replay, forged decisions, cross-claim evidence contamination, and freshly re-signed policies that weaken the mandatory whole-object authority floor.

### Reproducible examples and distribution

- Added repository dogfoods for end-to-end reconstruction, joint parameter fitting, independent PBR materials, hard-surface topology, modular assembly, articulated geometry, and benchmark coverage.
- Added a dependency-free `demo/` page that explains the current release boundary and routes to reproducible examples rather than treating opaque screenshots as proof.
- Kept the distributable runtime singular under `skills/refas/` with public JSON Schemas under `schemas/` and Node.js 20+ support.

### Known limits

RefAs 1.0 does not claim fully resolved terminal 3D orientation from ambiguous single views, unseen manufacturer-internal mechanisms, or calibrated simulation-ready mass/collider/actuator truth without additional evidence. See [the archived limitations](docs/archive/v1/known-limitations.md).

This release intentionally contains no development-iteration identity in public schemas, runtime APIs, or deployable skill instructions.
