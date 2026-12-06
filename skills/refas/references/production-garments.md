# Garment panels, seams, collars and deformation

Use this guide to construct garment panels, join sleeve and torso boundaries,
author collar rolls, place trim and fit deformation to a target character.

- [Panel layout and garment envelope](#establish-the-shape)
- [Seam and armhole continuity](#make-a-seam-continue-in-position-and-direction)
- [Collar rolls, lapels and hardware](#build-the-fold-then-its-outline)
- [Cloth shading and fold inspection](#judge-fabric-under-stable-lighting)
- [Character fitting and deformation](#make-the-garment-wearable)

## Establish the shape

Set a common frame and scale from labelled dimensions. Distinguish circumference,
flat width and surface length; conflicting dimension types are not interchangeable.
Locate front, side and back landmarks for neckline, chest, waist, hem, armholes,
elbows and cuffs. Keep intentional openings open. An inferred body or lining is
a fit aid, not additional source evidence.

When sewing patterns are supplied, identify front/back panels, sleeve pieces,
collar stand and collar leaf; record their seam pairings and grain directions.
Use the sewing line as the joined boundary and keep seam allowance distinct
from the finished garment outline. Without patterns, construct the visible
3D panels from section curves and retain uncertainty about the flat pattern.

Author a sparse cloth cage through the required sections. For explicit outline
or section curves, use `sample_profile` and `build_surface` from
`surface_patch.py`; see [surface interpolation](production-surfaces.md#create-surfaces-from-outlines-and-sections).
Define torso support, collar root, roll and free edge as related boundaries.
Panels forming one shell share named seam boundaries. The
[rolled-section example](production-surfaces.md#interpolate-corresponding-sections)
shows independently shaped sections and their interpolation.

For oversized garments, preserve wearing ease at chest, shoulder and sleeve.
Shape the torso and sleeves as one envelope with the required shoulder slope,
arm-body gap, hem width and neckline opening. A dropped shoulder may require a
shared control surface or local sculpt rather than a cylinder attached to a
fitted torso. Locate reference-supported tension folds, compression folds and
hanging folds; place cage rows or sculpt displacement in those regions.

## Make a seam continue in position and direction

Construct continuous seams from shared boundary vertices with consistent
winding. Space adjacent rows to carry the tangent direction across the seam.
Welding closes a positional gap; it does not repair a tangent discontinuity,
collapsed faces or a pole concentrated at an underarm concavity.

Shape the sleeve cap into the torso armhole and distribute its turn across
several rows. Preserve sleeve length and cuff position while adjusting the
cap. Inspect the underarm from front and rear oblique views, including the
subdivision and thickness result.

`bridge_boundaries(..., closed=True)` joins prepared disjoint loops with equal
vertex counts in the same cage. Align seam phase and source winding and supply
explicit correspondence. See [boundary bridging](production-surfaces.md#join-existing-cage-boundaries)
for staged recovery and native interpolation. Bridging does not design the
sleeve cap or establish wearing clearance.

Separately subdivided borders can pull apart, and tight support loops can pinch
a welded seam. Correct border ownership, row spacing or pole placement in the
cage, then reevaluate subdivision. Retain the previous native before joining
objects when the join changes later object or vertex selection.

## Build the fold, then its outline

Construct a collar stand around the neckline, then roll the collar leaf outward
from it. For a lapel, define the roll line from the front opening and carry the
cloth section over it. Use connected strips or declared overlaps; a flat chest
polygon does not supply the roll's depth.

Control section width, depth and roll height independently. Trace neck root →
roll → free edge in front, side and back sections. Check the leaf's clearance
from shoulder and chest, including the side/back projection. Shape notch and
tips on that rolled surface, with one continuous boundary for each collar edge
and lapel notch.

Apply thickness with a softened fold radius. Inspect neckline, inner surface,
rim, lapel-to-body gap and collar-to-shoulder gap. Place piping on the evaluated
cloth surface. If thickness is fixed, resolve intersections through curvature,
spacing or fold position. If variable thickness is permitted, define minimum,
taper and protected regions before applying the
[thickness field](production-surfaces.md#grade-a-thickness-field).
The field does not measure shell clearance.

Create buttons and buckles in a local mounting frame. Use `place_on_surface`
on the evaluated cloth, with a ray toward the intended outer layer and a
tangent along it. The mounting normal comes from that surface. Regenerate
dependent mounts when an initial-build adjustment changes the host; use the
[assembly mounting and binding operations](production-assemblies.md) for
subsequent attachment behavior.

## Judge fabric under stable lighting

Set base colour, roughness and metal response separately. Convert sRGB/hex
swatches to linear values for linear shader inputs. Compare diffuse cloth and
metal hardware under the same fixed review light: a bright environment can
make dark cloth read grey.

Inspect fold cross-sections and grazing highlights to distinguish curvature
from a painted crease or roughness change. Compare inner and outer fold surfaces
at fixed camera and lighting before adjusting material values. A static draped
mesh, skeletal deformation and cloth simulation are separate authored outputs;
select the required method before interpreting a still render as motion evidence.

## Make the garment wearable

Import a copy of the actual target character. Inspect scale, rest pose, body
surface, skeleton and weights, then fit the garment envelope to that pose.
A lowered-arm jacket needs sleeve repositioning and reshaping for a T-pose rig;
chest parenting does not deform sleeves. Preserve the source body. Intentional
body masking is a separate delivery choice and does not establish clearance.
If the character omits covered skin, retain the original undershirt when it is
the fit target and report missing body coverage.

Place deformation loops around shoulder, armhole, elbow, collar and torso
bends. Transfer or author weights, normalize them and inspect chest/arm
influences; nearest surfaces can transfer the wrong bone between sleeve and
torso. Attach ornaments and straps to their intended surface or rigid segment.

For trim on a fitted shell, bind to an explicit outer triangle. Transport each
cross-section in that triangle's orthonormal frame to retain thickness; do not
apply a nonlinear displacement independently to cloth and trim. Follow the
[surface-binding coordinate requirements](production-assemblies.md#follow-a-deforming-surface-with-an-attached-section).
Check joins between sections: local rigid transport does not ensure strip
continuity or clearance from lining and hardware.

After correcting fit and weights, use corrective shapes for pose-dependent
collapses or intersections and test intermediate blends. Preserve the character
body. Bake corrective weights with the bone action when the consumer cannot
evaluate authoring drivers. In the tested Blender glTF NLA export, matching
track names combine involved actions into one clip; verify exported clip names
and key timestamps.

Exercise rest pose, arm raise, elbow flexion and torso bend/twist, including
intermediate frames. Inspect front, side, back and underarm views for body
penetration, collapsed folds, reversed faces and detached details. Distinguish
intentional neck/front/hem/cuff openings from tears. Record the character and
tested range; a proxy supports proxy-fit coverage, and one character does not
establish other sizes.

Use [retopology and data transfer](production-topology.md#retopologize-for-function)
when rebuilding or reducing the mesh. Apply required static modifiers before
skinning/export, or bake a delivery mesh while retaining the editable source.
Reopen the exported skin and animation and play them in the declared consumer.
Record whether the delivered motion is simulated, baked or skeletal.
