# Surface construction and native form editing

Use the section for the chosen construction or edit. These recipes operate on
authored native geometry. Their synthetic dimensions illustrate the operation;
derive the shape from the original using [reference analysis](production-form.md).
Read [interface fitting](production-assemblies.md) when separate parts must seat,
overlap or move together.

| Task | Sections |
| --- | --- |
| Primary surfaces | [Native cage](#shape-a-sparse-native-cage), [sections](#interpolate-corresponding-sections), [boundary surfaces](#create-surfaces-from-outlines-and-sections), [enclosure](#compose-an-enclosure-around-an-inset) |
| Mesh construction edits | [Host features](#shape-a-feature-in-the-host-faces), [boundary bridge](#join-existing-cage-boundaries) |
| Form deformation | [Sculpt](#reshape-the-whole-or-a-masked-region), [local targets](#edit-several-local-targets-with-a-fixed-surrounding-cage), [evaluated surface](#fit-the-evaluated-surface-to-measured-samples), [lattice](#shape-a-region-with-an-editable-lattice) |
| Material walls | [Inward wall](#give-an-authored-skin-an-inward-wall), [thickness field](#grade-a-thickness-field) |
| Cuts and openings | [Prepared solid operations](#cut-or-combine-prepared-forms), [blind recess](#cut-a-blind-recess-from-a-surface-outline), [native cutter](#use-a-native-cutter-for-other-boolean-constructions) |
| Surface finish | [Engraving](#engrave-a-path-on-the-form), [curves](#shape-cables-and-trim-with-native-curves), [paint](#paint-a-surface-finish-on-the-host) |

## Shape a sparse native cage

Use a native cage when a small network of vertices can describe the observed
outline, broad fields and their turns. Place the perimeter and interior rails
in three dimensions before adding Subdivision. A projected outline joined to
one flat face has no interior curvature controls. Share vertices across an
integral crease; keep a separate boundary where the source shows a gap.

The example below is one synthetic folded panel, not a profile to repeat across
different parts. Its negative-Y field is planar, its positive-Y field has
independently authored width and height changes, and a separately placed shared
rail is a deliberate break. Its six positions do not follow a fixed fraction
of the outside width. One omitted quad forms a real opening. The selected crease
weights retain that break, and vertex creases retain the opening's corners;
the curved outside rail is
left free to round. Shape a rounded opening with appropriate perimeter controls
instead of applying these corner choices to every rim.

```python
import bpy

rows = [
    [(0.00,-.60,0), (0.00,-.42,0), (0.00,-.18,0), (0.00,0,0),
     (0.00,.16,.08), (0.00,.39,.13), (0.00,.60,.06)],
    [(.22,-.63,0), (.22,-.42,0), (.22,-.18,0), (.22,.03,0),
     (.22,.19,.13), (.22,.44,.22), (.22,.66,.10)],
    [(.58,-.65,0), (.58,-.42,0), (.58,-.18,0), (.58,.07,0),
     (.58,.21,.16), (.58,.48,.29), (.58,.70,.14)],
    [(.96,-.62,0), (.96,-.42,0), (.96,-.18,0), (.96,.04,0),
     (.96,.19,.14), (.96,.43,.25), (.96,.65,.12)],
    [(1.30,-.55,0), (1.30,-.39,0), (1.30,-.16,0), (1.30,.02,0),
     (1.30,.15,.09), (1.30,.35,.16), (1.30,.54,.07)],
    [(1.55,-.48,0), (1.55,-.34,0), (1.55,-.14,0), (1.55,0,0),
     (1.55,.12,.04), (1.55,.27,.07), (1.55,.44,.02)],
]
columns = len(rows[0])
def vertex(row, column):
    return row * columns + column

faces = []
for row in range(len(rows) - 1):
    for column in range(columns - 1):
        if (row, column) == (2, 1):
            continue  # No face spans the opening.
        faces.append((vertex(row,column), vertex(row+1,column),
                      vertex(row+1,column+1), vertex(row,column+1)))
mesh = bpy.data.meshes.new('Folded cage')
mesh.from_pydata([point for row in rows for point in row], [], faces)
mesh.update()
panel = bpy.data.objects.new('Folded panel', mesh)
bpy.context.collection.objects.link(panel)

ridge = {vertex(row, 3) for row in range(len(rows))}
flat_leaf = {vertex(row, column) for row in range(len(rows)) for column in range(4)}
rim = {vertex(2,1), vertex(3,1), vertex(3,2), vertex(2,2)}
edge_faces = {edge.key: 0 for edge in mesh.edges}
for polygon in mesh.polygons:
    polygon.use_smooth = True
    for key in polygon.edge_keys:
        edge_faces[key] += 1
creases = mesh.attributes.new('crease_edge', 'FLOAT', 'EDGE')
for edge in mesh.edges:
    ids = set(edge.vertices)
    angular_rim = ids <= rim
    angular_border = edge_faces[edge.key] == 1 and ids <= flat_leaf
    if ids <= ridge or angular_rim or angular_border:
        creases.data[edge.index].value = 1.0
        edge.use_edge_sharp = True
corners = mesh.attributes.new('crease_vert', 'FLOAT', 'POINT')
for index in rim:
    corners.data[index].value = 1.0

smooth = panel.modifiers.new('Curved field', 'SUBSURF')
smooth.subdivision_type = 'CATMULL_CLARK'
smooth.levels = smooth.render_levels = 2
wall = panel.modifiers.new('Inward wall', 'SOLIDIFY')
wall.thickness = .018
wall.offset = -1.0
wall.use_even_offset = True
controls = panel.vertex_groups.new(name='Curved field controls')
controls.add([vertex(row,column) for row in (2,3) for column in (4,5)],
             1.0, 'REPLACE')
panel.vertex_groups.new(name='Break rail').add(sorted(ridge), 1.0, 'REPLACE')
```

After assigning vertex-group data, retrieve crease attributes again by name
before later writes. A held Blender attribute reference can resolve to another
data layer after custom-data changes. This example finishes its crease writes
before assigning the group and does not reuse those references afterward.

Inspect the evaluated shape: the wide flat leaf, the abrupt shared rail and
the curved field should remain distinct, and a ray through the opening should
reach the other side. Subdivision can shrink or round the cage outline;
support-loop spacing or selected crease weights determine where that happens.
Edge creases alone can still move an opening's corner vertices; the four vertex
creases above keep those explicitly angular corners in place.
Use supporting rows to control a finite-width transition, rather than assigning
a hard crease to a surface that should turn continuously. A bevel changes an
edge treatment; it does not supply a missing broad curved field. Do not sharpen
all edges to compensate for an incorrect cage.

The stack smooths the outer cage before adding its inward wall. Check the rim,
inner wall and nearby parts together; inward offset alone does not guarantee
clearance. A blind recess needs its own walls and floor instead of an omitted
face. Other shells and decoration must leave a through-opening unobstructed.

After saving and reopening the native, continue with ordinary vertex edits;
there is no shape generator to rerun. Move the interior break to new observed
positions independently of the outside and opening, then adjust the curved
field. The rail's end points stay fixed; its adjoining faces share the edit:

```python
import bpy

panel = bpy.data.objects['Folded panel']
rail = panel.vertex_groups['Break rail'].index
points = sorted((point for point in panel.data.vertices
                 if any(weight.group == rail for weight in point.groups)),
                key=lambda point: point.co.x)
for point, y in zip(points, (0, .05, .115, .075, .03, 0), strict=True):
    point.co.y = y
group = panel.vertex_groups['Curved field controls'].index
for point in panel.data.vertices:
    if any(weight.group == group for weight in point.groups):
        point.co.z += .035
panel.data.update()
```

When several controls need different displacements and the intervening vertices
should move with them, use the [joint local edit](#edit-several-local-targets-with-a-fixed-surrounding-cage)
on the saved cage. It retains this Subdivision/Solidify stack and selected
creases; choose a region that leaves the intended crease, rim and attachments
outside it. Targets address basis vertices, not points on the evaluated skin.
Subdivision can move that skin beyond the edited region, so inspect the broad
field and its neighbouring boundaries after the edit.

Choose a different cage layout when the next part has different face regions,
returns or openings. Section surfaces, boundary patches, sculpting and ordinary
unsmoothed faces remain useful alternatives; this example adds no fixed method
priority or automatic reference interpretation.

## Interpolate corresponding sections

Use `surface_patch.build_sections` when successive cross-sections and
corresponding features such as a crest, a hollow or an edge describe the form.
A native cage, curves or sculpting can supply those controls as well; choose
by the shape and the next edit. Locate the major outline corners and the
boundaries of broad faces before sampling. Each part needs its own section
layout: a flat field, angular side and rolled edge differ from a continuously
curved band. A carrier surface can locate contacts without determining those
exterior faces. Use the form guide's image-to-plane mapping when explicit
source-view landmarks help place the initial sections.

Author each section with `LINEAR` (two points) or `BEZIER` (four
points) segments. Every section must have the same segment count and order;
put the same feature at the same segment junction even when its position moves.
This correspondence applies within one surface; a different part can need a
different segment layout. Preserve both broad face regions and the line where
their directions change.

`parameters` gives one strictly increasing station value per section; it need
not be a coordinate axis. `profile_divisions` gives one positive interval count
per segment, shared by all sections. `section_divisions` gives one count per
adjacent station pair. This retains every authored section and segment junction
without arc-length resampling or a separate grid/indexing implementation.

```python
from surface_patch import build_sections

# Synthetic cover: broad plane, sloping side, small rolled turn, straight return.
# Author the coordinates from the reference for a real part.
sections = [
    [('LINEAR', ((-.42, 0, .32), (.20, 0, .32))),
     ('LINEAR', ((.20, 0, .32), (.42, 0, .18))),
     ('BEZIER', ((.42, 0, .18), (.45, 0, .159), (.47, 0, .13), (.47, 0, .10))),
     ('LINEAR', ((.47, 0, .10), (.47, 0, .02)))],
    [('LINEAR', ((-.56, .45, .32), (.30, .45, .32))),
     ('LINEAR', ((.30, .45, .32), (.56, .45, .12))),
     ('BEZIER', ((.56, .45, .12), (.60, .45, .089), (.64, .45, .08), (.64, .45, .045))),
     ('LINEAR', ((.64, .45, .045), (.64, .45, -.035)))],
    [('LINEAR', ((-.46, 1, .32), (.32, 1, .32))),
     ('LINEAR', ((.32, 1, .32), (.44, 1, .235))),
     ('BEZIER', ((.44, 1, .235), (.47, 1, .214), (.49, 1, .195), (.49, 1, .17))),
     ('LINEAR', ((.49, 1, .17), (.49, 1, .025)))],
]
profile_divisions = [1, 1, 5, 1]
panel = build_sections('Faceted cover', sections=sections,
    parameters=[0, .45, 1], profile_divisions=profile_divisions,
    section_divisions=[2, 2], interpolation='LINEAR',
    feature_names=['inner', 'break', 'roll-start', 'roll-end', 'edge'])

# Smooth only the rolled faces. Retain the deliberate break as an ordinary
# sharp edge selection; broad planes and straight returns keep flat shading.
for face in panel.data.polygons:
    # Face columns follow the declared profile intervals, even as height varies.
    column = face.index % sum(profile_divisions)
    face.use_smooth = sum(profile_divisions[:2]) <= column < sum(profile_divisions[:3])
crease = panel.vertex_groups['feature:break'].index
crease_ids = {v.index for v in panel.data.vertices
              if any(g.group == crease for g in v.groups)}
for edge in panel.data.edges:
    if all(i in crease_ids for i in edge.vertices):
        edge.use_edge_sharp = True

# Deepen only the free return. The broad face and its break stay in place.
edge = panel.vertex_groups['feature:edge'].index
for vertex in panel.data.vertices:
    if any(g.group == edge for g in vertex.groups):
        vertex.co.z -= .015
panel.data.update()
wall = panel.modifiers.new('Inward wall', 'SOLIDIFY')
wall.thickness, wall.offset = .012, -1
wall.use_even_offset = False

# A different part has its own curved section, not another copy of the cover.
band = build_sections('Curved band', sections=[
    [('BEZIER', ((-1, 0, .05), (-1, 0, .24), (-.72, 0, .24), (-.72, 0, .05)))],
    [('BEZIER', ((-1.05, .65, .07), (-1.05, .65, .29), (-.74, .65, .29), (-.74, .65, .07)))],
], parameters=[0, .65], profile_divisions=[8], section_divisions=[2],
   interpolation='LINEAR', feature_names=['left', 'right'])
for face in band.data.polygons:
    face.use_smooth = True
band_wall = band.modifiers.new('Band wall', 'SOLIDIFY')
band_wall.thickness, band_wall.offset = .01, -1
band_wall.use_even_offset = False
```

The cover's broad field remains in one plane while its outline changes at the
middle station. The break's position, side slope, roll and return depth vary
independently at each station. The sloping face turns at `break`; only the roll uses
curved handles. Linear longitudinal interpolation retains the authored change
of direction. The band uses a different profile and real transverse curvature.
These are synthetic choices, not a default armor template. Select smooth/sharp
shading from the authored regions after the geometry reads correctly. Size any
later bevel to the edge; it should not consume the broad face or move its break.

Save and reopen the native before the next block. These new break positions
reshape both adjoining fields while retaining the outside rails, end profiles,
roll and return. Edit the full sampled rail, including the intermediate rows;
the vertex group is a selection, not a live section generator.

```python
import bpy

panel = bpy.data.objects['Faceted cover']
group = panel.vertex_groups['feature:break'].index
rail = sorted((point for point in panel.data.vertices
               if any(weight.group == group for weight in point.groups)),
              key=lambda point: point.co.y)
for point, x in zip(rail, (.20, .295, .39, .355, .32), strict=True):
    point.co.x = x
panel.data.update()
```

The wall extends inward from this independently authored exterior. Its inward offset
does not change the broad face or the return's depth. The modifier value is not
an exact surface-normal thickness at every bend; see the
[inward-wall recipe](#give-an-authored-skin-an-inward-wall) for that distinction. Inspect the rim and
the underside at both ends and the middle before placing it on a carrier.
Fit the intended pads or flange, then inspect the free gap; area-wide projection
would replace this exterior with the carrier's shape. Where a panel crosses
an aperture or joint, shape or trim that panel's own boundary to preserve the
opening. Cutting only the underlying body leaves later panels across the bore.

Build the receiving body to fit behind these finished sections. For a top panel,
compare the carrier's upper surface with the panel's inner face at the same
positions; for a side panel, use its local outward direction. Include both the
wall and the intended free clearance. Check broad interior points as well as
the perimeter, and sample between authored rows where either surface bends.
If the provisional carrier crosses the panel, reshape or recess that carrier
while retaining the required visible skin. Use `inspect --intersections` to
check the changed carrier against its scene neighbors and later the whole
assembly, including its declared motion states. A deliberately mating pad needs
an actual receiving face; acknowledge only its bounded contact region when
necessary. Native ray casts or a temporary Boolean can answer a supplementary
local question. See [native intersection inspection](production-topology.md#inspect-intersections-and-motion).
A distant clean silhouette and valid individual meshes do not establish this
assembled fit.

The default `CUBIC` uses cubic Hermite interpolation with one shared derivative
per station along each sampled rail: centered spanning secants inside, one-sided
secants at the ends. It interpolates already sampled profile columns between
stations; transverse curvature still comes from the authored endpoints and
handles. The mathematical rails have continuous first derivatives;
the output is their sampled mesh, not an exact continuous CAD surface. CUBIC
can overshoot and does not guarantee smoothness across profile junctions or
prevent intersections. Use `interpolation='LINEAR'` for deliberate straight
longitudinal spans. Inspect ridges, hollows and end transitions in the render.

Choose `interpolation='PCHIP'` when each coordinate of a rail must stay
between neighboring station values. For example, matching heights at the
start and end of a seat keep that span level even beside a steep rise.
The cubic uses a shared slope per coordinate, zero at plateaus and reversals,
a weighted harmonic mean inside monotone runs and limited one-sided slopes
at the ends. Two stations give straight rails. Orient the input axes to the
dimensions to preserve. Rotating the input can change the result. Check
oblique faces, transverse profiles, modifier output and clearance separately.

The result has `section:0`, `section:1`, … groups for the authored rows and
`feature:<name>` groups along segment junctions. Omitted feature names default
to `0`, `1`, … . Groups are ordinary selections, not live profile controls.
Choose enough samples for the needed curvature while keeping later edits
manageable. A division count of one creates a coarse cage; native Subdivision
can then change its shape and move it away from the authored sections. Add
thickness, crease weights, shading or shape keys deliberately. No caps, seam
weld, modifiers, control objects or handler are added. For branching boundary
networks or explicit end-boundary control, use the patch operation below.

## Create surfaces from outlines and sections

Use `surface_patch.py` when a network of outlines and cross-sections describes
the intended shape. Add interior boundaries at a crown, shoulder or crease;
four perimeter curves alone may not control the face between them. Use section
profiles or another native construction when those controls better express the
interior. `sample_profile` samples explicit `LINEAR`
segments (two control points) or cubic `BEZIER` segments (four control points).
For straight spans, omitting `divisions` retains only the authored corners. Supply one positive count per segment for curved profiles or for an exact match to a neighbouring boundary. Choose the controls from the reference before sampling: smooth
interpolation cannot supply a missing fold, panel break or proportion.

`build_surface` creates ordinary mesh patches from named boundaries. Each
patch lists **bottom, right, top, left**; bottom/top run left-to-right and
left/right run bottom-to-top, not around the perimeter. Each use is
`(boundary_name, reverse)`; opposite sides need equal sample counts. Reusing
the same name shares actual vertex IDs. Equal coordinates under different
names do not request a global weld. Corners must meet consistently.
Samples correspond by index, not arc length: align feature junctions on opposite
profiles, or split the patch at a shoulder, fold or opening corner. Equal counts
alone do not align those features.

For a concave outline or an opening, place the corner junctions and split the
surrounding face into four-sided regions. Choose each connector in three
dimensions; shrinking the whole outline toward its average point can make
those regions cross. The following complete example authors one asymmetric
window surround. Its left face is flat, its right face rises across a shared
fold to an explicitly bowed outer rail, and its six-sided mouth continues into
a returned wall. An interior shoulder separates the broad face from the slope
down to the mouth. All four rails are independently specified; the shoulder is
not interpolated at a fixed fraction of the outer-to-mouth distance.

```python
import bpy
from surface_patch import sample_profile, build_surface
from surface_mount import place_on_surface

def line(a, b):
    return sample_profile([('LINEAR', (a, b))])

outer = [(-.58,-.38,0), (0,-.42,0), (.62,-.36,.248),
         (.60,.40,.24), (0,.44,0), (-.62,.36,0)]
shoulder = [(-.44,-.28,0), (0,-.30,0), (.42,-.25,.215),
            (.40,.29,.20), (0,.33,0), (-.46,.27,0)]
mouth = [(-.28,-.16,0), (0,-.18,0), (.25,-.12,.10),
         (.24,.18,.096), (0,.22,0), (-.30,.16,0)]
throat = [(-.28,-.16,-.06), (0,-.18,-.06), (.25,-.12,.04),
          (.24,.18,.036), (0,.22,-.06), (-.30,.16,-.06)]
edges, patches = {}, {}
for i in range(6):
    j = (i + 1) % 6
    edges[f'outer:{i}'] = line(outer[i], outer[j])
    edges[f'shoulder:{i}'] = line(shoulder[i], shoulder[j])
    edges[f'mouth:{i}'] = line(mouth[i], mouth[j])
    edges[f'throat:{i}'] = line(throat[i], throat[j])
    edges[f'face:{i}'] = line(outer[i], shoulder[i])
    edges[f'inset:{i}'] = line(shoulder[i], mouth[i])
    edges[f'depth:{i}'] = line(mouth[i], throat[i])
# Only this outside span curves; the matching mouth and throat stay straight.
edges['outer:2'] = sample_profile([('BEZIER',
    (outer[2], (.72,-.12,.33), (.72,.18,.35), outer[3]))], divisions=[4])
for rail, points in (('shoulder', shoulder), ('mouth', mouth), ('throat', throat)):
    edges[f'{rail}:2'] = sample_profile([
        ('LINEAR', (points[2], points[3]))], divisions=[4])
for i in range(6):
    j = (i + 1) % 6
    patches[f'face:{i}'] = ((f'outer:{i}', False), (f'face:{j}', False),
                           (f'shoulder:{i}', False), (f'face:{i}', False))
    patches[f'inset:{i}'] = ((f'shoulder:{i}', False), (f'inset:{j}', False),
                            (f'mouth:{i}', False), (f'inset:{i}', False))
    patches[f'return:{i}'] = ((f'mouth:{i}', False), (f'depth:{j}', False),
                             (f'throat:{i}', False), (f'depth:{i}', False))
surround = build_surface('Folded window surround', boundaries=edges, patches=patches)
wall = surround.modifiers.new('Material thickness', 'SOLIDIFY')
wall.thickness, wall.offset = .008, -1
wall.use_even_offset = False
bevel = surround.modifiers.new('Small edge radius', 'BEVEL')
bevel.width, bevel.segments = .0015, 2

# A rigid foot has its own shape and one explicit contact plane.
footprint = [(-.025,-.018,0), (.025,-.018,0),
             (.025,.018,0), (-.025,.018,0)]
vertices = footprint + [(x,y,.025) for x,y,z in footprint]
faces = [(0,3,2,1), (4,5,6,7), (0,1,5,4),
         (1,2,6,5), (2,3,7,6), (3,0,4,7)]
mesh = bpy.data.meshes.new('Mounting foot')
mesh.from_pydata(vertices, [], faces)
mesh.update()
foot = bpy.data.objects.new('Mounting foot', mesh)
bpy.context.collection.objects.link(foot)
place_on_surface(foot, surround,
    ray_origin=(-.44,-.27,.25), ray_direction=(0,0,-1), tangent=(1,0,0),
    contact_points=footprint, clearance=.0005, max_distance=.30, max_gap=.0008)
```

Each `shoulder` edge belongs to the outside face and the inset face; each
`mouth` edge belongs to an inset face and a return wall. No face spans the
aperture. The fold uses shared `face:1`, `face:4` and adjoining `inset` edges. The return depth and
material thickness are separate choices. Four quads express the bowed outside
span while its mouth remains straight; the other planar fields stay sparse.
The fold and this selected curvature need no Subdivision. Add samples or curved
profiles where the observed surface turns continuously, retaining the same
boundary samples on adjoining patches.

After saving and reopening, move only the right shoulder. Both incident face
fields follow the same vertices; the authored outer, mouth and return-wall
vertices stay fixed. Solidify and Bevel may change the evaluated inner wall
as adjacent faces turn; inspect its thickness and clearance after the edit.
The mounting foot sits on the unchanged left field.

```python
import bpy

surround = bpy.data.objects['Folded window surround']
group = surround.vertex_groups['boundary:shoulder:2'].index
for point in surround.data.vertices:
    if any(weight.group == group for weight in point.groups):
        point.co.x += .025
        point.co.z += .035
surround.data.update()
```

The four boundaries determine the interior with Coons interpolation; their
samples are not resampled, apart from Blender's native float32 mesh storage.
The joined patches have one cage boundary at each reused name, not two
separately generated edges. Boundary and patch vertex groups
support later ordinary mesh edits. Native Solidify, Bevel, Subdivision or Shape
Keys can be added deliberately; no control objects, handler or rebuild are
required to edit the saved mesh. Use a modest cage density and inspect the
evaluated form. The operation does not guarantee tangent continuity, prevent
all interior intersections or judge reference resemblance. Inspect a neutral or
reflective material for unintended folds and reflection breaks, distinguishing
intentional creases. If the generated interior is unsuitable, change the patch
layout, section controls or construction; retain required shared boundaries and
clearances. More samples do not fix incorrect curvature. Inspect the mouth from
an oblique view: the visible depth should come from its returned wall, and
background should appear through the intended aperture. The foot is fitted
rigidly to one named host rather than moving its vertices onto whichever panel
is nearest. After a host edit, fit it again or use
[native surface binding](production-assemblies.md#keep-rigid-hardware-attached-during-later-edits)
when the target topology remains compatible.

For a window surround, define the opening and the surrounding frame's width,
depth and inward return together. A pillar has a section between different
glass boundaries; collapsing both glass edges onto one line removes that
section. Derive removable panels or moving glazing from the same design
curves with deliberate inset/clearance, while retaining separate objects for
their motion. Use linear boundaries for planar features instead of smoothing
every edge. Add hardware in its local mounting frame and use the evaluated
host with [`place_on_surface`](production-assemblies.md#mount-rigid-details-on-the-actual-surface)
at initial placement, or `bind_on_surface` when the rigid detail must follow
later host edits.

## Compose an enclosure around an inset

Use this construction when a lens, display or glazing belongs inside a shaped
housing. Resolve its crown, shoulders, side depth and lower return together.
Read which surrounding face covers each insert edge: an upper edge can stay
free while its lower and side edges seat inside the surround. Keep the receiving
opening in that face network, then fit the separate insert behind its lip.
Retain the visible optical face's full outline; a bright centerline does not
recover an eye-shaped lens. Inspect the whole mouth from the intended views.

Choose each broad field's section before connecting its landmarks. Independent
rail names do not curve the faces between them. Where the source has camber,
place interior controls in both directions and evaluate that geometric shape.
Where it has a plane or angular break, retain those face directions and the
break's position. Smooth shading and a small bevel do not supply this distinction.

This synthetic sensor enclosure combines two curved cheek fields with a planar
front, a deliberately two-plane roof window and exact receiving surfaces. The
middle cheek controls shape longitudinal and transverse camber. Native
Subdivision rounds only the fields whose interior edges are left uncreased;
selected creases and fixed corners retain this example's faceted fields and
mating boundaries. Those choices describe this design, not a prescription to
sharpen every enclosure or fit every opening with straight corners. A rounded
rim needs its own controls and a seat fitted to its evaluated boundary.

```python
import bpy, bmesh, math
from mathutils import Vector

# +Y is forward. The upper and lower breaks bound curved cheek fields.
# Each station independently places their interior camber controls.
sections = [
    [(0,-.44,.48),(.17,-.44,.45),(.28,-.44,.33),(.26,-.44,.12),(.13,-.44,.04),
     (0,-.44,.025),(-.13,-.44,.04),(-.26,-.44,.12),(-.28,-.44,.33),(-.17,-.44,.45)],
    [(0,-.20,.57),(.23,-.20,.52),(.35,-.18,.37),(.32,-.17,.10),(.16,-.16,.015),
     (0,-.16,0),(-.16,-.16,.015),(-.32,-.17,.10),(-.35,-.18,.37),(-.23,-.20,.52)],
    [(0,0,.51),(.25,0,.51-.05/.23*.25),(.43,.02,.35),(.36,.04,.095),(.18,.05,.005),
     (0,.05,-.005),(-.18,.05,.005),(-.36,.04,.095),(-.43,.02,.35),(-.25,0,.51-.05/.23*.25)],
    [(0,.20,.45),(.23,.20,.40),(.40,.23,.28),(.34,.25,.075),(.17,.26,.005),
     (0,.26,-.01),(-.17,.26,.005),(-.34,.25,.075),(-.40,.23,.28),(-.23,.20,.40)],
    [(0,.52,.390),(.21,.52,.390-.05/.23*.21),(.32,.52,.27),(.29,.52,.10),(.15,.52,.035),
     (0,.52,.02),(-.15,.52,.035),(-.29,.52,.10),(-.32,.52,.27),(-.21,.52,.390-.05/.23*.21)],
]
vertices, faces, curved_faces = [], [], set()
def ring(points):
    ids = list(range(len(vertices),len(vertices)+len(points)))
    vertices.extend(tuple(p) for p in points)
    return ids
def bridge(a,b):
    faces.extend((a[i],a[(i+1)%len(a)],b[(i+1)%len(b)],b[i]) for i in range(len(a)))
def make(name,points,polygons):
    data = bpy.data.meshes.new(name)
    data.from_pydata(points,[],polygons)
    bm = bmesh.new(); bm.from_mesh(data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(data); bm.free(); data.update()
    obj = bpy.data.objects.new(name,data)
    bpy.context.collection.objects.link(obj)
    return obj

body = [ring(row) for row in sections]
for station in range(4):
    for side in range(10):
        if station in (1,2) and side in (0,9):
            continue  # These omitted roof faces become the glazing aperture.
        if side in (1,2,7,8):
            curved_faces.add(len(faces))
        a,b = body[station],body[station+1]
        faces.append((a[side],a[(side+1)%10],b[(side+1)%10],b[side]))
faces.append(tuple(reversed(body[0])))

# The flat front field turns into a real mouth, wall, seat and deep floor.
mouth = [(0,.52,.32),(.17,.52,.31),(.23,.52,.27),(.21,.52,.14),(.12,.52,.11),
         (0,.52,.10),(-.12,.52,.11),(-.21,.52,.14),(-.23,.52,.27),(-.17,.52,.31)]
inward = [(0,-1),(-.6,-.8),(-1,0),(-.8,.6),(-.6,.8),
          (0,1),(.6,.8),(.8,.6),(1,0),(.6,-.8)]
def inset(points,amount,y):
    return [(x+amount*dx,y,z+amount*dz) for (x,_,z),(dx,dz) in zip(points,inward)]
rim = ring(mouth)
seat_outer = ring([(x,.485,z) for x,y,z in mouth])
seat_inner = ring(inset(mouth,.014,.485))
floor = ring(inset(mouth,.014,.44))
bridge(body[-1],rim); bridge(rim,seat_outer)
bridge(seat_outer,seat_inner); bridge(seat_inner,floor)
faces.append(tuple(floor))

# Roof glazing is intentionally two planes; its seating faces use those planes.
roof = [body[1][9],body[1][0],body[1][1],body[2][1],
        body[3][1],body[3][0],body[3][9],body[2][9]]
roof_points = [vertices[i] for i in roof]
roof_directions = [(1,1),(0,1),(-1,1),(-1,0),(-1,-1),(0,-1),(1,-1),(1,0)]
slope, pane_drop, pane_wall = .05/.23,.006,.004
vertical_wall = pane_wall*math.sqrt(1+slope*slope+.3*.3)
def roof_rail(amount,drop):
    return [(x+amount*dx,y+amount*dy,
             .51-.3*(y+amount*dy)-slope*abs(x+amount*dx)-drop)
            for (x,y,z),(dx,dy) in zip(roof_points,roof_directions)]
roof_seat = ring(roof_rail(0,pane_drop+vertical_wall))
roof_inner = ring(roof_rail(.014,pane_drop+vertical_wall))
bridge(roof,roof_seat); bridge(roof_seat,roof_inner)
housing = make('Sensor enclosure',vertices,faces)

# Smooth only the two curved fields. Their interior edges remain uncreased.
# The deliberately faceted regions and exact mating boundaries remain fixed.
data = housing.data
edge_faces = {edge.key:[] for edge in data.edges}
fixed = set()
for face in data.polygons:
    face.use_smooth = face.index in curved_faces
    if not face.use_smooth:
        fixed.update(face.vertices)
    for key in face.edge_keys:
        edge_faces[key].append(face.index)
edge_crease = data.attributes.new('crease_edge','FLOAT','EDGE')
for edge in data.edges:
    if not (len(edge_faces[edge.key])==2 and set(edge_faces[edge.key]) <= curved_faces):
        edge_crease.data[edge.index].value = 1
        edge.use_edge_sharp = True
corner_crease = data.attributes.new('crease_vert','FLOAT','POINT')
for index in fixed:
    corner_crease.data[index].value = 1
# Give tight returns one coherent material cage before curving its free fields.
wall = housing.modifiers.new('Inward material wall','SOLIDIFY')
wall.thickness,wall.offset = .006,-1
wall.solidify_mode,wall.nonmanifold_thickness_mode = 'NON_MANIFOLD','CONSTRAINTS'
wall.edge_crease_rim = 1
smooth = housing.modifiers.new('Curved cheek fields','SUBSURF')
smooth.levels = smooth.render_levels = 2
for name,ids in (
    ('Curved shoulders',[body[row][side] for row in (1,2,3) for side in (2,8)]),
    ('Lower break',[body[2][3],body[2][7]]),('Pocket floor',floor),
    ('Optical pocket',rim+seat_outer+seat_inner+floor),
    ('Mating boundaries',roof+roof_seat+roof_inner+rim+seat_outer+seat_inner)):
    housing.vertex_groups.new(name=name).add(ids,1,'REPLACE')

# Author the optic against the nominal Y=.485 ledge, then fit it below.
front,back = inset(mouth,.004,.496),inset(mouth,.004,.485)
optic_faces = [(i,(i+1)%10,20) for i in range(10)]
optic_faces += [(i,i+10,(i+1)%10+10,(i+1)%10) for i in range(10)]
optic_faces.append(tuple(reversed(range(10,20))))
optic = make('Seated front optic',front+back+[(0,.510,.215)],optic_faces)
top,bottom = roof_rail(.003,pane_drop),roof_rail(.003,pane_drop+vertical_wall)
pane_faces = [(0,1,5,6,7),(1,2,3,4,5),(15,14,13,9,8),(13,12,11,10,9)]
pane_faces += [(i,(i+1)%8,(i+1)%8+8,i+8) for i in range(8)]
pane = make('Seated roof glazing',top+bottom,pane_faces)
for obj in (optic,pane):
    obj.parent = housing

# Complex Solidify can perturb even its nominal exterior slightly. Fit these
# rigid inserts within 0.1 mm. This fresh housing has identity transforms;
# ray coordinates and translations below share that same frame.
bpy.context.view_layer.update()
receiving = housing.evaluated_get(bpy.context.evaluated_depsgraph_get())
for obj,ids,axis in ((optic,range(10,20),Vector((0,1,0))),
                     (pane,range(8,16),Vector((0,0,1)))):
    offsets = []
    for index in ids:
        point = obj.matrix_world@obj.data.vertices[index].co
        hit,seat,normal,_ = receiving.ray_cast(point+axis*.003,-axis)
        if not hit or normal.dot(axis)<.5:
            raise ValueError('Receiving face missing or misoriented')
        offsets.append((seat-point).dot(axis))
    if max(offsets)-min(offsets)>1e-6 or max(map(abs,offsets))>.0001:
        raise ValueError('Revise the seat; one bounded rigid translation cannot fit it')
    obj.location += axis*(sum(offsets)/len(offsets))
```

Inspect the neutral whole and a grazing side view. The cheeks must have geometric
camber in both directions while the front remains planar and the roof retains
its deliberate break. The two curved fields are part of the same enclosing
cage; they do not end as detached strips. Hide the inserts to inspect the real
mouth, walls, shelf and floor. The roof has an open interior, while the front
has a blind optical pocket. No old host face spans either mouth.

Dimensions are in metres. The optic's 4 mm corner adjustment follows declared
inward directions; it is not a uniform edge-normal gap. Its rear plane rests
on the actual ledge. The roof pane's two planes have 4 mm normal thickness and
share their underside planes with the seat. The build fits each rigid insert
to those evaluated planes; Complex Solidify can perturb even its nominal
exterior slightly. This bounded translation is specific to the two authored
planar seats, not a general fit solver. Inspect the inward material wall separately:
this example forms the material cage with Complex Solidify before Subdivision.
Its creased rim and wider front land leave room at the receiving corners.
Reversing this stack can cross the inner wall at a tight return; inspect actual
sections after either order. Its modifier value does not certify final thickness
or clearance at every bend.
After custom-data changes, retrieve crease attributes again by name before
writing them; this build finishes those writes before creating groups.

Save and reopen the native before the next block. Change the curved-field
controls, lower break and pocket floor independently. The mouth, bearing seat
and inserts stay fixed; the shared surrounding surfaces follow the edit.

```python
import bpy

housing = bpy.data.objects['Sensor enclosure']
groups = {name:housing.vertex_groups[name].index
          for name in ('Curved shoulders','Lower break','Pocket floor')}
for point in housing.data.vertices:
    weights = {weight.group for weight in point.groups}
    if groups['Curved shoulders'] in weights:
        point.co.x += .025 if point.co.x > 0 else -.025
        point.co.z += .012
    if groups['Lower break'] in weights:
        point.co.z -= .012
    if groups['Pocket floor'] in weights:
        point.co.y -= .020
housing.data.update()
```

These are basis controls: evaluate the curved skin after the edit. A fixed cage
boundary alone does not hold an arbitrary subdivided surface fixed; retain the
receiving creases and inspect actual seat contact after editing. This example
keeps its two fitted seating planes through these particular edits. Preserve
only the relationships the actual design needs. A mouth change requires changing
its return, seat and insert boundary from that new design as well.

To reposition the complete optical feature, move its shared mouth, receiving
walls, ledge and floor together with the optic. The enclosing perimeter and roof
stay fixed while the intervening front faces change:

```python
import bpy

housing = bpy.data.objects['Sensor enclosure']
pocket = housing.vertex_groups['Optical pocket'].index
for point in housing.data.vertices:
    if any(weight.group == pocket for weight in point.groups):
        point.co.z += .008
housing.data.update()
bpy.data.objects['Seated front optic'].location.z += .008
```

Inspect twisted faces, the inward wall and adjacent parts after moving the
complete pocket; its receiving surfaces and fitted insert must stay aligned.

## Shape a feature in the host faces

| Observed relationship | Native construction | Check during shaping |
| --- | --- | --- |
| Continuous skin, crease or pressed rib | Split the host along the feature rails. Move the shared crest or valley vertices and design both side slopes. | A section through the fold shows the intended turn. Every interior rim edge has two incident faces. |
| Integral raised land or recessed pocket | Select the host faces across the fold and inset the region together. Shape the return and floor inside that perimeter. | Inspect depth, wall angle and remaining material. The old spanning face would close the cavity and must be absent. |
| Removable cover on a bent seat | Cut the receiving skin and derive the cover and its bearing from that footprint. See [seated covers](production-assemblies.md#cut-a-seated-cover-from-the-housing). | Compare the seam, backed land and return at both ends and midspan. |
| Moving link, cover or hinge | Keep the joint axis, pivot hierarchy and moving shell independent of the seat. | Inspect the gap and occlusion through the requested motion. |
| Applied graphic or contacting hardware | Use a material/decal, or mount the separate foot to the actual seat. | Look behind the foot and along the surface from an oblique view. |

The following native edit operates on an ordinary, single-user hard-surface cage in Object Mode before rigging or custom normals. First cut the footprint into the host, including the edge where the receiving surface changes direction. Supply the connected face indices inside that footprint, surrounded by retained host faces. Set `land_width` and signed `relief_depth` in mesh-local units. Use a positive width, negative depth for a depression, and a width and depth that fit the local section and remaining wall.

```python
import bmesh

bm = bmesh.new()
try:
    bm.from_mesh(host.data)
    bm.faces.ensure_lookup_table()
    footprint = [bm.faces[i] for i in face_indices]
    bm.normal_update()
    bmesh.ops.inset_region(
        bm, faces=footprint, use_boundary=True, use_even_offset=True,
        use_interpolate=True, thickness=land_width, depth=relief_depth,
    )
    bm.normal_update()
    bm.to_mesh(host.data)
    host.data.update()
finally:
    bm.free()
```

This edits one region across its internal edges. Follow the rim around the bend in wireframe and inspect the floor and outside skin in section. If a varying slope or asymmetric return defines the design, position the inner rail and floor vertices directly. For a sharp continuous fold, moving the existing rail can already supply the required shape. Joining objects, welding nearby vertices or projecting an overlay cannot remove the buried faces of a stacked construction. Preserve UV splits and material assignments at the perimeter, and inspect new rim UVs if they will carry a texture.

## Join existing cage boundaries

Use `bridge_boundaries` from `boundary_bridge.py` to connect two existing open
edge chains or two closed loops in one ordinary mesh. Choose equal-length ordered vertex indices
with explicit `boundary_a[i]` to `boundary_b[i]` correspondence. Each selected
edge must have exactly one adjacent face; the boundaries must be disjoint.
Boundary positions set the transition span. Place them where the source's
fold or panel transition begins and ends before joining.

```python
from boundary_bridge import bridge_boundaries

joined = bridge_boundaries(
    cage, boundary_a, boundary_b,
    cuts=6, interpolation="SURFACE", smoothness=1.0,
    max_bulge=allowed_world_bulge, material_index=patch_material_slot,
)
patch_group = cage.vertex_groups.new(name="TransitionInterior")
patch_group.add(joined["newVertices"], 1.0, "REPLACE")
```

For a complete armhole, collar or other loop, also pass `closed=True`. List at
least three distinct vertices per loop without repeating the first at the end;
the helper includes each last-to-first edge. The chosen starting vertices and
order define the cyclic correspondence, without a nearest-point or twist
guess. Prepare compatible source-face winding before joining; the helper will
not flip existing faces to make an incompatible request pass.

`cuts` sets the number of interior rows. `SURFACE` uses Blender's native
interpolation from adjacent faces in cage-local coordinates. `smoothness`
controls that native blend; it is not a physical radius or prescribed tangent.
Use `LINEAR` for an intentional straight connection. Adjacent faces can make
SURFACE overshoot or fold; revise the source transition or deliberately choose
LINEAR instead of assuming the smoother option is better. `max_bulge`, when given,
limits each new vertex's world distance from its corresponding boundary-to-
boundary segment. It does not certify the entire patch or surrounding scene.

The helper stages the operation on a copy, verifies actual correspondence and
shared-edge winding, rejects degenerate/folded patches and preserves original
cage elements and supported layers. It returns the inserted vertex/face indices,
ordered rows, span range and observed vertex bulge without writing a file.
The original object survives; its mesh datablock is replaced. Keep its previous
native revision for recovery. A failed call retains the original mesh and the
caller's selection/context.

Open chains use the native bridge operator. Closed loops first create the
declared cyclic faces, then use native edge-ring subdivision for interior rows.
Both paths retain the same geometry and preservation checks.

The result is an ordinary connected cage: reopen it and edit its new rows using
native Blender tools. This is a one-time topology edit, with no live rebuild
handler. Supported original UV/color/weight/material/crease data stay intact;
inspect and author the new patch's UVs as required. Use a visible, unparented,
static, unshared mesh with supported local modifiers. Shape keys, animation,
custom normals, construction roles and managed fixed-topology sweep outputs
are refused. Explicitly prepare a separate ordinary cage when baking a source
whose topology contract must remain intact.

Changing connectivity can affect existing Solidify/Subdivision normals and the
evaluated neighborhood even when source vertices are unchanged. Inspect actual
thickness, nearby clearance and both sides of the connection. Native blending
does not promise exact G1/G2 continuity or global intersection freedom. Very
distant coordinates or extreme feature-scale differences can fail float checks;
recenter or revise the representation when needed.

## Reshape the whole or a masked region

`from sculpt import sculpt_brush` edits an existing single-user mesh in Object
Mode. `center`, `radius`, GRAB `delta` and DRAW/FLATTEN `direction` use world
coordinates. Lengths use the scene's world coordinate unit. Radius is positive.
The brush has a smooth radial falloff and touches only the selected support.

| Operation | Inputs | Effect |
| --- | --- | --- |
| `GRAB` | `delta=(x,y,z)` | Moves the supported cage by a weighted world displacement |
| `DRAW` | `direction`, signed `strength` | Moves along a chosen world direction |
| `INFLATE` | signed `strength` | Moves along the cage's world-space vertex normals |
| `SMOOTH` | `strength` in 0..1, optional `iterations` | Relaxes neighboring cage positions |
| `FLATTEN` | `direction`, `strength` in 0..1 | Moves toward the plane through `center` |

`mask` can be existing vertex indices or a weighted vertex-group name. Omit it
for the whole cage. `pin_boundary=True` freezes open boundary vertices. Optional
`symmetry=('X',)` reflects the brush about world planes through
`symmetry_origin`; overlapping reflected brushes do not add their strengths.
Do not impose symmetry when the source is asymmetric.

```python
from sculpt import sculpt_brush

# body is an existing scene mesh. Read the whole form before choosing these
# world-space measurements; the numbers illustrate the call, not a reference.
result = sculpt_brush(body, operation='GRAB', center=(1.2, 0, 0.3),
                      radius=0.9, delta=(0.1, 0, 0.08))
sculpt_brush(body, operation='SMOOTH', center=(1.2, 0, 0.3),
             radius=0.5, strength=0.2, iterations=2)
```

The result reports affected/changed vertex counts, maximum displacement and
storage error. A brush outside the mesh can return `no-effect`; it is not a
shape improvement. Inspect the render after a meaningful edit.

The object, parent, materials, UVs, groups and modifiers remain ordinary Blender
data. Existing shape keys receive the same local displacement, retaining their
relative offsets. The brush edits the **base cage**, before modifiers, posing
and active shape-key deformation. Its center is not a hit on the evaluated
surface. Inspect both the base and evaluated form, especially with armatures,
Boolean operands or large deformations. The helper does not add vertices,
guarantee thickness or prevent intersections. Invalid or unrepresentable edits
restore the stored coordinates. Use `edit_region` for supported explicit handle
targets and sampled distance bounds instead of treating this brush as a solver.

## Edit several local targets with a fixed surrounding cage

Use `edit_region` from `local_edit.py` when several different target positions
must shape one local region together. Supply existing vertex indices or a binary
vertex group, and absolute world-space target positions for the handle vertices.
Keep attachment rows, intended crease lines and protected outline vertices out
of the region. Every outside coordinate stays unchanged; this does not freeze
the evaluated shell normals or margins at its boundary.

This complete metre-scale example creates a small panel and edits two handles
without applying or removing its native finish modifiers. Run it as an ordinary
production authoring script, then choose the region and targets from your own
feature rather than copying this synthetic shape.

```python
import bpy
from mathutils import Vector
from local_edit import edit_region

data = bpy.data.meshes.new("Panel cage")
data.from_pydata(
    [((x-2)*0.1, (y-2)*0.1, 0.0) for y in range(5) for x in range(5)], [],
    [(y*5+x, y*5+x+1, (y+1)*5+x+1, (y+1)*5+x)
     for y in range(4) for x in range(4)],
)
panel = bpy.data.objects.new("Panel", data)
bpy.context.scene.collection.objects.link(panel)
shell = panel.modifiers.new("Thickness", "SOLIDIFY")
shell.thickness, shell.offset = 0.003, -1.0
bevel = panel.modifiers.new("Edge finish", "BEVEL")
bevel.width, bevel.segments = 0.001, 2
panel.modifiers.new("Shading", "WEIGHTED_NORMAL")
region = [y*5+x for y in range(1, 4) for x in range(1, 4)]
targets = {i: panel.matrix_world @ data.vertices[i].co + Vector((0, 0, dz))
           for i, dz in ((12, 0.008), (17, 0.004))}
result = edit_region(
    panel, region=region, handles=targets,
    max_displacement=0.012, tolerance=0.00005,
    shell_pairs=[{"name": "panel_shell", "vertex": 12,
                  "min": 0.0025, "max": 0.0035}],
)
```

For a second edit, pass new **absolute world targets** to the same ordinary
panel and region. Optional `distances` entries use
`{"name": "width", "vertices": (a, b), "min": low, "max": high}`.
Optional `obstacles` entries use `{"name": "backing", "object": backing,
"vertices": sample_indices, "direction": inward, "min": low, "max": high}`.
Choose sample indices, directions and bounds from the actual feature; omit
bounds that do not express a requirement. The returned record identifies what
was observed. A directional ray must hit the first front-facing surface within its
declared range; a miss or back-facing first hit is a conflict, not a skipped
sample. Ray distance is not shortest clearance, and these cage-origin samples
do not measure the entire final shell against the obstacle.

The helper fairs the **displacement**, keeping a zero-move rest pose unchanged,
and applies all handles as hard targets. It has no per-handle falloff radius or
persistent control objects. It checks both hard targets and the realized free
displacement after native float storage. An unresolved coordinate precision or
near-grazing ray is rejected instead of reporting a precise fit.
Size bounds measure declared cage vertex pairs. Shell-pair bounds measure the
distance between verified corresponding sides of one supported simple Solidify
at the selected source vertices. They measure the **Solidify prefix**, before
Bevel and Weighted Normal; they are not final finish thickness, normal thickness
or a global minimum wall guarantee. The source may have optional Subdivision,
supported plain Solidify, Bevel, then Weighted Normal, each at most once and in
that order. Modifiers retain their identities, settings and matching
viewport/render visibility. Subdivision must be enabled Catmull-Clark with
equal positive viewport/render levels; Solidify must remain enabled.
Shape keys, shared mesh data, animation, parent/constraint dependencies and
other modifier stacks are outside this operation.

For the saved `Folded panel` from the [native cage example](#shape-a-sparse-native-cage),
this edit gives two interior controls different targets and solves the six
remaining region vertices together, leaving the rim and crease cage fixed:

```python
import bpy
from mathutils import Vector
from local_edit import edit_region

panel = bpy.data.objects['Folded panel']
region = [row * 7 + column for row in (1, 2, 3, 4) for column in (4, 5)]
targets = {i: panel.matrix_world @ panel.data.vertices[i].co + Vector(delta)
           for i, delta in ((18, (0, 0, .03)), (26, (0, .012, .015)))}
result = edit_region(panel, region=region, handles=targets,
                     max_displacement=.05, tolerance=.00005)
```

With Subdivision, indices, targets, distance pairs and ray origins still refer
to the **basis cage**. The evaluated skin need not pass through a target and
can move outside the cage region. Inspect its actual form, opening and adjacent
parts; a projected surface landmark is not automatically a cage-handle target.
Nonempty `shell_pairs` are rejected with Subdivision because original-vertex
pairing no longer describes the subdivided shell. Without Subdivision, the
verified Solidify-prefix observations above remain available: they temporarily
exclude later finishes and restore their visibility even on failure.

If a bound, target, numerical solve or supported-state check fails, the call
raises `ValueError` and retains its input coordinates and native data. A conflict
means this proposed displacement failed; it does not prove no other shape can
satisfy the requirements. The operation does not trade away a handle target to
make another bound pass. Change the target, region or construction deliberately
and try again from the retained source.

On success, the same ordinary mesh, finish modifiers and per-element data remain. Reopen the
native and call with new absolute targets, or use ordinary mesh editing without
this module. Later edits need fresh observations. Inspect garment layers from
the side and the hard-surface crease in context: smoother displacement is not
automatically better source geometry. Use native proportional editing or a
lattice directly when those controls suit the correction. Large rotations,
rigid-detail preservation and continuous collision avoidance are not promised.

## Fit the evaluated surface to measured samples

Use `local_edit.fit_surface` when the cage has the right structure but its
finished profile or surface height misses a known target. Keep the controls
sparse. For example, correct a subdivided rim from the side and preserve the
next station. On an orthographic image, convert the annotated profile position
to a world distance from an exterior scan origin using the same camera frame
and scale as the review. For a view along −Z, a scan from X=0.15 toward −X
that must reach X=0.103 has target 0.047. Use independent scans for other
view directions. Do not infer a surface depth from one silhouette.

```python
from local_edit import fit_surface

# Existing rim, in world metres. Vertices 12 and 19 control its right edge.
scan = dict(direction=(-1, 0, 0), view=(0, 0, -1))
result = fit_surface(
    rim, controls={12: (1, 0, 0), 19: (1, 0, 0)},
    samples=[
        dict(name='lip', origin=(.15, .02, 0), **scan,
             target=.047, tolerance=.0003),
        dict(name='neighbor', origin=(.15, .04, 0), **scan,
             target=None, tolerance=.0004),
    ], max_displacement=.012, probe=.0005)
```

- With `view`, measure this object's first outer profile along the scan,
  including the evaluated shell. Start beyond the whole section. The view
  must be perpendicular to the scan. Interior lines and occlusion by other
  objects require separate inspection.
- Omit `view` for the distance to a front-facing first ray hit. For example,
  a ray from (0, 0, .1) along −Z to Z=.01 has target .09. The hit can change
  faces during deformation. Use `target=None` to hold a named distance within
  its tolerance. Include at least one positive target.
- Each control has one world axis. Only those basis vertices move. Use the
  static mesh and modifier order supported by `edit_region` above. The solver
  measures finite differences over 1–24 controls and 1–96 samples. Use a
  probe larger than storage tolerance (default 1e-5 world units) and no
  larger than the displacement limit. Each sample tolerance must cover
  storage tolerance. Damping regularizes the step. Keep probes clear of
  grazing rays and silhouette switches.
- Review `result['observations']` and check unsampled sections, neighbors
  and intersections after the edit. A miss, unresolved solve or failed
  bound restores the original coordinates. If the profile requires a new
  crease or opening, rebuild that boundary before fitting again.

## Shape a region with an editable lattice

Use Blender's native `LATTICE` and Lattice modifier when a small control cage
expresses a broad local shape change. This is useful for adjusting a housing,
belt or collar volume while retaining the host's base mesh. Place and size the
cage around the intended region; use the host modifier's vertex group when the
affected region needs an explicit boundary. Inspect the transition into the
unchanged surface, not only the most displaced controls.

Create and edit the cage through ordinary `bpy`. For an existing cage and host:

```python
host = bpy.data.objects["Housing"]
cage = bpy.data.objects["HousingCage"]
modifier = host.modifiers.new("Local shape", "LATTICE")
modifier.object = cage
```

Reuse that modifier on subsequent edits instead of stacking a fresh deformation.
Link the cage into the current scene and keep it enabled and visible in the
active view layer. Its `hide_render` flag may be set; the cage is a control
object, not rendered geometry. Off-scene lattice dependencies are unsupported
for native submission. Mesh cutters use the separate explicit construction
role in [construction meshes](#use-a-native-cutter-for-other-boolean-constructions);
that role does not change lattice delivery rules.

Native save/reopen and exact-name object protection record the cage's grid,
interpolation, control positions, group weights, shape keys and animation.
Protect unchanged cages and neighboring objects when revising a host. A cage
edit can intentionally change the host's evaluated surface, so choose protection
names accordingly. `inspect` provides a compact cage summary; select the host
to observe its evaluated geometry or topology. Cage controls do not contribute
surface triangles or the rendered asset bounds. Check useful intermediate poses
when the cage animates; native preservation does not establish collision-free
motion, fitting quality or export readiness.

Every scene lattice must be resolved before delivery. For a static result,
apply the intended deformation at the selected frame through ordinary `bpy`,
remove the cage, and inspect the resulting mesh in a recoverable edit before
exporting. Earlier native revisions retain the editable controls. Required
animated deformation needs deliberate baking or rebuilding into the delivered
mesh/rig; applying a modifier at one frame does not bake that motion.

## Repair local folds in an inward wall

Use the [intersection inspector](production-topology.md#inspect-intersections-and-motion)
to isolate a fold that appears only after adding thickness. Correct a
crossing source skin first. Resolve contact between separate objects at
their mating surfaces.

For final inspection, follow the inside highlight across the entire
return. A valley or spike can remain after all crossings are gone. Use
`require_oriented=True` with `max_move=0` to inspect without editing.
The result is `clear` for a passing wall or `blocked` when work remains.
Read `initialOrientation` separately from the intersection count. It is
`None` if a prerequisite failed. Otherwise `nonpositiveEdges` and
`nonpositiveTriangles` count unique reversed or collapsed projections.
`firstEdge` and `firstTriangle` locate examples by evaluated outer
vertex indices, in sorted order. Do not use them as cage indices.

Keep a pre-edit revision and identify what already fits. For a cuff,
freeze the seam controls and compare the outside crease in a section.
For a housing, protect the seat and measure the gap to the neighboring
part. A fixed cage point can still move on the subdivided surface.
Set a separate allowance for the evaluated exterior and for the sharpest
acceptable turn. Derive these from the accepted contour, clearance and
surface finish. Do not loosen a known limit to clear a crossing.

Use a connected, single-user, static open mesh without a parent at unit
scale. Optional Catmull-Clark Subdivision at matching levels precedes Simple
Solidify with positive thickness, offset -1 and filled rims. Disable even
offset, flip, clamping and thickness groups. Work before other modifiers.

```python
from wall_repair import repair_inward_wall

# Illustrative limits for a scene in metres. Use the part's own allowances.
result = repair_inward_wall(
    skin, movable=editable_indices, max_move=.001,
    max_exterior_move=.0006, max_turn_degrees=20.,
    meters_per_unit=1., tolerance_m=1e-8, require_oriented=True,
)
if result["status"] == "repaired":
    print(result["peakVertex"], result["peakFace"], result["peakTriangle"])
    print(result["maxExteriorMove"], result["maxTurnDegrees"],
          result["maxTriangleTurnDegrees"])
else:
    print(result["status"], result["reason"])
```

Here each permitted control can move up to 1 mm and each evaluated
exterior vertex up to 0.6 mm. Both distances use object units. Omit
`movable` to allow automatic selection across the cage. Omitting
`max_exterior_move` leaves the exterior without its own distance cap.
`max_turn_degrees` defaults to 180°. It now bounds both polygon and
triangle normal changes. A warped quad can keep its average normal while
a corner twists. When Blender changes the diagonal, both triangle splits
are checked using corresponding corners. An existing angle limit may
therefore reject an edit that used to pass.

The helper ranks local edits using peak and RMS exterior travel in wall
widths, peak normal turn, RMS face turn and RMS change in signed bend
angles along shared edges. Broad motion carries extra weight. It tests
smaller moves toward the original. The edge solve uses up to 48 controls
and `max_iterations` iterations. Up to 24 offsets spread along cage
normals over at most 12 wall widths. If the preferred edit turns over
30° or no edit passes, a second solve can ease pressure across nearby
controls. This threshold selects a search strategy. The second solve
requires an edge proposal and at most 10,000 exterior triangles. It uses
up to 16 allowed controls and six iterations. Search is finite and may
miss solutions.

The default checks corresponding edge directions and triangle areas on
changed regions. The whole-layer option also searches for reversals
outside the crossing patch and on crossing-free inputs. It checks both
layers' original and final triangle splits. Up to three proposals can
receive a further fit of at most nine iterations each, also subject to
`max_iterations`. Each fit uses up to 16 allowed controls and 10,000
unique triangle triples. A large mesh can still be inspected. The budgets
apply from the original, including any earlier correction in the call.
An unresolved reversal restores the original. A tight bend can fail this
conservative projection check. Inspect the connecting rim separately.

- `clear` leaves the wall alone. Without `require_oriented=True`, a
  crossing-free wall returns early. `blocked` restores the original. For a tight
  return that cannot fit, add sections or rework the profile at the bend.
  Invalid inputs raise an error.
- `repaired` requires a complete clear wall scan at the supplied tolerance.
  `changed` and `maxMove` describe cage edits. Locate the most displaced
  exterior vertex (`peakVertex`), most turned polygon (`peakFace`) and
  triangle corner indices (`peakTriangle`) on the evaluated exterior.
  These are zero-based evaluated indices, distinct from cage indices.
  `rmsExteriorMove`, `rmsTurnDegrees` and `rmsBendDegrees` summarize the
  whole exterior. The bend measure approximates curvature on warped faces.

Reopen and compare the same section, outer highlight and inside edge
against the baseline under fixed lighting. Inspect peak locations and the
whole silhouette. Reject a new flat spot, pinch or opened seam even when
RMS movement is small. Check actual spacing, neighbors and motion states
separately. Preserving nominal thickness and paired vertex lengths cannot
establish minimum material thickness.

## Give an authored skin an inward wall

Shape one exterior skin with the planar fields, angular breaks and curved
returns the part needs. Add its material wall inward from that skin; separately
shrinking or scaling another outline does not maintain normal wall spacing at
curved corners. Keep exterior shape, material thickness, mounting clearance and
edge finish independently editable.

For an open skin, orient normals outward and establish units and rigid
object/parent transforms before adding native Simple/EXTRUDE Solidify.
`offset=-1` retains the authored outer skin; the later small bevel intentionally
finishes its edges. Even offset can improve spacing at bends, but neither it nor
the thickness property guarantees exact normal spacing or a global minimum on
a faceted cage. Inspect the actual inner wall at planes, bends and curved
corners. If offsets cross or an inner radius collapses, revise the cage,
thickness or local construction. Clamping can reduce thickness. An existing
closed wall needs no second Solidify; author explicit inner geometry when its
shape has a separate design requirement.

Run this synthetic construction in an empty scene. Coordinates are metres,
with unit object and parent scale. One exterior has a broad plane, a shared
angular crease, a rolled shoulder, rounded corners and a free rim. Four lands
rise from one closed carrier cage to meet its planar underside. Solidify makes
a closed material wall, a retained Boolean cuts through it, then Bevel finishes
the edges. The hole is through the shell; the carrier below remains a separate
part. Cut every intervening part if an assembly passage is required.

```python
import bpy
import bmesh
import math
from mathutils import Matrix

bpy.context.scene.unit_settings.scale_length = 1.0

# One authored exterior: flat field, rolled shoulder, rounded corner and rim.
width, height, corner, roll, rise = .110, .060, .012, .008, .010
thickness = .002

def ring(w, h, radius, z):
    points = []
    for x, y, start in ((w/2-radius,h/2-radius,0),
                        (-w/2+radius,h/2-radius,90),
                        (-w/2+radius,-h/2+radius,180),
                        (w/2-radius,-h/2+radius,270)):
        for step in range(9):
            angle = math.radians(start + step*90/8)
            points.append((x+radius*math.cos(angle), y+radius*math.sin(angle), z))
    return points

rows = []
for step in range(17):
    angle = math.pi*step/32
    spread = roll*math.sin(angle)
    rows.append(ring(width+2*spread, height+2*spread,
                     corner+spread, rise+roll*math.cos(angle)))
rows.append(ring(width+2*roll, height+2*roll, corner+roll, 0))
n = len(rows[0])
vertices = sum(rows, [])
faces = [tuple(range(n))]
faces += [(k*n+i, (k+1)*n+i, (k+1)*n+(i+1)%n, k*n+(i+1)%n)
          for k in range(len(rows)-1) for i in range(n)]
mesh = bpy.data.meshes.new('Independent outer skin')
mesh.from_pydata(vertices, [], faces)
bm = bmesh.new()
bm.from_mesh(mesh)
# Split first, then move one side: a real shared angular crease in the cage.
bmesh.ops.bisect_plane(bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
    plane_co=(-.035,0,0), plane_no=(1,0,0), dist=1e-8)
for vertex in bm.verts:
    vertex.co.z += max(0, -.035-vertex.co.x)*.20
bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
bm.to_mesh(mesh)
bm.free()
mesh.update()
shell = bpy.data.objects.new('Independent shell', mesh)
bpy.context.collection.objects.link(shell)
wall = shell.modifiers.new('Inward material wall', 'SOLIDIFY')
wall.solidify_mode = 'EXTRUDE'
wall.thickness, wall.offset = thickness, -1
wall.use_even_offset = True
wall.use_quality_normals = True
wall.thickness_clamp = 0

# Cut the closed material wall. The source skin and native cutter stay editable.
bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=.009, depth=.060,
                                   location=(.015,0,.010))
cutter = bpy.context.object
cutter.name = 'Shell aperture'
cutter['refas_role'] = 'construction'
cutter.hide_render = True
cutter.display_type = 'WIRE'
cutter.hide_set(True)
cut = shell.modifiers.new('Actual through opening', 'BOOLEAN')
cut.operation, cut.solver, cut.object = 'DIFFERENCE', 'EXACT', cutter
finish = shell.modifiers.new('Small edge finish', 'BEVEL')
finish.width, finish.segments = .0003, 2
finish.limit_method = 'ANGLE'

# Four flat receiving lands rise out of one closed carrier cage.
# Contacts lie beneath the broad plane; the surrounding carrier stays lower.
xs = [-.050,-.030,-.022,0,.022,.030,.050]
ys = [-.030,-.020,-.012,0,.012,.020,.030]
points = [(x,y, rise+roll-thickness if i in (1,2,4,5) and j in (1,2,4,5)
           else -.006) for j,y in enumerate(ys) for i,x in enumerate(xs)]
points += [(x,y,-.010) for y in ys for x in xs]
faces = []
for j in range(6):
    for i in range(6):
        a = j*7+i
        faces += [(a,a+1,a+8,a+7), (a+49,a+56,a+57,a+50)]
boundary = list(range(7)) + [j*7+6 for j in range(1,7)]
boundary += list(range(47,41,-1)) + [j*7 for j in range(5,0,-1)]
faces += [(a,a+49,b+49,b) for a,b in zip(boundary,boundary[1:]+boundary[:1])]
data = bpy.data.meshes.new('Receiving carrier cage')
data.from_pydata(points, [], faces)
data.update()
carrier = bpy.data.objects.new('Receiving carrier', data)
bpy.context.collection.objects.link(carrier)
carrier.vertex_groups.new(name='mating:lands').add(
    [j*7+i for j in (1,2,4,5) for i in (1,2,4,5)], 1, 'REPLACE')
datum = bpy.data.objects.new('Shell datum', None)
bpy.context.collection.objects.link(datum)
for obj in (shell, cutter, carrier):
    obj.parent = datum
    obj.matrix_parent_inverse = Matrix.Identity(4)
datum.location = (.12,-.04,.08)
datum.rotation_euler = (.18,-.24,.14)
bpy.context.view_layer.update()
```

Save a native revision, then run the following block after reopening it. This
selected width edit retains the corner/return profiles and wall modifier,
while moving the receiving lands with the shell. The carrier's boundary and
base stay fixed; its connected support slopes adapt. Keep the lands within
usable support and inspect clearance around the finished shell. These contacts
sit under the unchanged plane. A changing curved underside needs a refit to its
actual surface; nominal thickness or a common parent cannot determine contact.

```python
import bpy

shell = bpy.data.objects['Independent shell']
carrier = bpy.data.objects['Receiving carrier']
increase = .010  # The shell gains 10 mm in width; its return radius stays fixed.
for vertex in shell.data.vertices:
    if abs(vertex.co.x) > 1e-7:
        vertex.co.x += increase/2 if vertex.co.x > 0 else -increase/2
shell.data.update()

# Move the receiving lands with the same width edit. Their support slopes adapt;
# the carrier's outer wall and base remain at their original coordinates.
lands = carrier.vertex_groups['mating:lands'].index
for vertex in carrier.data.vertices:
    if any(g.group == lands and g.weight > 0 for g in vertex.groups):
        vertex.co.x += increase/2 if vertex.co.x > 0 else -increase/2
carrier.data.update()
bpy.context.view_layer.update()
```

Inspect the full modifier result, including the aperture wall and free rim.
This example's sampled normal distances are about 2.000 mm on its planar and
angled faces and 2.015–2.043 mm at three curved-corner samples, before and after
the edit. Finite faceting explains the difference from its nominal 2 mm; these
observations do not certify every point or a manufacturing tolerance.

`grade_thickness` in the [field example](#grade-a-thickness-field)
returns numeric vertex values; it does not build or measure this wall.
The [paired-lap example](production-assemblies.md#shape-both-sides-of-an-overlap) uses thickness and
clearance along authored station directions, rather than normal wall distances.

## Grade a thickness field

Treat shell thickness as a design constraint. Where it is fixed, revise
curvature, panel spacing or local shape to resolve interference. Where it may
vary, `grade_thickness` from `thickness_field.py` grades explicit vertex values
along supplied edges while retaining minimums and protected values. All lengths
must share one unit; `max_gradient` is thickness change per edge length. This
helper returns a numeric field without constructing or measuring a geometric
wall or checking collisions. Use the [inward-wall recipe](#give-an-authored-skin-an-inward-wall)
when the task is to make the material wall itself.
Requested and minimum thicknesses may be scalars or per-vertex values; optional
`caps` maps vertex indices to upper thickness bounds. Protected indices retain
their requested values. Conflicting bounds return `FAIL` without a field.

For a reviewed mesh, apply non-rigid object/parent transforms first. This
example converts source coordinates and thickness to metres, then maps an
accepted field to a dedicated group on the intended ordinary Solidify modifier.
Use no even-thickness correction, clamping or inverted group influence:

```python
from thickness_field import grade_thickness

scale = bpy.context.scene.unit_settings.scale_length
result = grade_thickness(
    [tuple(c * scale for c in vertex.co) for vertex in obj.data.vertices],
    [tuple(edge.vertices) for edge in obj.data.edges], requested_m,
    minimum=minimum_m, max_gradient=maximum_taper, protected=protected_ids,
)
if result['status'] != 'PASS':
    raise ValueError('No thickness field satisfies the declared bounds')
field = result['vertexThickness']
nominal = max(field)
group = obj.vertex_groups.get('ShellThickness') or obj.vertex_groups.new(name='ShellThickness')
for index, thickness in enumerate(field):
    group.add([index], thickness / nominal, 'REPLACE')
solidify.thickness = nominal / scale
solidify.vertex_group = group.name
solidify.thickness_vertex_group = 0.0
solidify.solidify_mode = 'EXTRUDE'
solidify.use_even_offset = False
solidify.thickness_clamp = 0.0
solidify.invert_vertex_group = False
```

For outward normals and an exterior to preserve, use `solidify.offset = -1`.
Reuse the intended modifier and inspect its actual evaluated interior, rims,
openings and neighboring parts. Subdivision or deformation can change the field
between source vertices; verify the resulting shell in required poses.

## Cut or combine prepared forms

`from mesh_form import boolean_form` takes a scene-linked target and prepared
mesh operand. Both must evaluate to closed, consistently wound solids at the
chosen stack position; the operand must be one connected solid. Use `DIFFERENCE` for an opening, `UNION` for a combined volume,
or `INTERSECT` to retain their overlap. Blender's native Exact Boolean stays
editable. The target cage, object identity, parent and existing layers survive;
the evaluated topology can change.

Construct an opening's empty volume from outside the outermost material at
the Boolean's insertion point through the intended tunnel or cavity depth.
Derive the host mouth, rim and tunnel from one aperture boundary. A cutter
starting at an independently placed rim can leave a solid cap ahead of it;
include the evaluated modifier prefix's outer extent along the cut direction.
Later bevels can shrink those bounds, so measuring the final stack can miss
material that the Boolean actually receives. Give every
later shell, support or trim crossing that empty volume a compatible opening,
or shape it outside the aperture.

```python
import bpy
from mathutils import Vector
from mesh_form import boolean_form

# New through-opening along world Y; X/Z place its authored mouth.
# A blind pocket instead ends at its deliberately chosen interior floor.
if body.modifiers.get('Opening') is not None:
    raise ValueError('Use an unused feature name; re-edit the existing cutter at its saved slot.')
modifiers = list(body.modifiers)
index = len(modifiers)
while index and modifiers[index - 1].type in {'BEVEL', 'WEIGHTED_NORMAL', 'TRIANGULATE'}:
    index -= 1
before = modifiers[index].name if index < len(modifiers) else None
visibility = [(m, m.show_viewport, m.show_render) for m in modifiers[index:]]
try:
    for modifier, _, _ in visibility:
        modifier.show_viewport = modifier.show_render = False
    bpy.context.view_layer.update()
    evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
    ys = [(evaluated.matrix_world @ Vector(corner)).y for corner in evaluated.bound_box]
finally:
    for modifier, viewport, render in visibility:
        modifier.show_viewport, modifier.show_render = viewport, render
    bpy.context.view_layer.update()
front, back = min(ys), max(ys)
margin = .02  # World units; extend beyond both faces of the measured prefix.
bpy.ops.mesh.primitive_cube_add(size=1, location=(1.15, (front + back) / 2, .15))
cutter = bpy.context.object
cutter.name = 'OpeningCutter'
cutter.scale = (.45, back - front + 2 * margin, .35)
boolean_form(body, 'Opening', operand=cutter, operation='DIFFERENCE', before=before)
```

This new-feature example measures the prefix before the trailing finish and
passes that same insertion boundary explicitly; without a finish it appends.
For a re-edit, keep the existing feature's owned cutter and saved slot. Measure
the prefix before that Boolean, excluding it and every later modifier, then
revise the retained cutter instead of rerunning this creation snippet.

The operand becomes an enabled construction mesh with `hide_render=True`.
It remains in the native scene and drives the Boolean; production framing and
GLB omit its own surface. Do not disable or unlink it. A prepared part is still
an ordinary asset until you explicitly use it as this operation's operand.
To reuse a cutter for a different feature, create a new object from a copied
mesh datablock and set its intended transform. A whole-object copy also copies
the existing feature ownership and is rejected; it is not an independent cutter.

By default, a new operation is placed before trailing Bevel/Weighted Normal/
Triangulate finishes; an existing operation keeps its position. Use
`before='ExistingModifierName'` to specify the intended position.
For an open shell, cut after Solidify has produced a closed solid. Cutting
before Solidify is supported only if that earlier stage is already solid.
Reusing the operation name edits that native
operation instead of stacking duplicates. Edit the retained cutter with
ordinary Blender tools for later corrections.

Use closed, consistently wound solids for predictable solid operations. Nearly
tangent surfaces, coplanar overlaps and self-intersections need inspection.
The helper rejects empty or unmeasurably changed results and disconnected unions;
UNION needs both a real overlap and added volume. Its current-frame solid/volume
observations do not establish freedom from self-intersections or suitable edge
flow. Inspect new face materials/UVs, the interior and the reopened export;
prepare a suitable deformation mesh if the result must bend.

## Keep openings editable with construction meshes

### Cut a blind recess from a surface outline

Use `cut_recess` from `recess.py` for a static solid with a convex pocket or
socket. It constructs and aligns the cutter, keeps an Exact Difference Boolean
and checks actual evaluated floor/wall geometry. The outline is an ordered,
strictly convex polygon in the selected tangent/bitangent plane; it closes
implicitly and must enclose the selected origin `(0, 0)`. Supply its coordinates
and all distances in Blender world units.
The floor is at `-depth` from the selected tangent plane, not at a constant
distance below every point of a curved exterior.

```python
from recess import cut_recess

recess = cut_recess(
    housing, "IntakeRecess",
    ray_origin=outside_point, ray_direction=toward_housing,
    tangent=along_intake,
    outline=opening_outline, depth=recess_depth,
    min_floor=remaining_floor, min_wall=remaining_side_wall,
    max_distance=search_distance,
)
```

Use the same host/name with revised outline or depth to edit that feature.
Selection excludes only its own previous Boolean, so repeated edits measure
from the original opening surface and do not accumulate depth. Keep the managed
Boolean last in the supported modifier stack. The ordinary cutter remains in
the native scene; its mesh outline and the Boolean stay editable. The helper
rebuilds its mesh from the explicit arguments, so reapply cutter-specific face
materials or manual edge edits afterward. It has no radius/bevel parameter and
does not infer changed parameters from arbitrary manual cutter edits.

The host must be an enabled static closed mesh with consistent winding. The
operation rejects invalid outlines, an unsupported scene state, a missed
surface, or insufficient sampled floor/wall material. A failed operation keeps
the accepted cutter and host state. The remaining-material limits describe the
declared axial and side probes; they do not certify a global minimum thickness
between samples. The origin, centroid and rim-derived samples are automatic;
`floor_samples` can add important interior UV points. Inspect the actual opening, side wall and floor from an
oblique or section view. Thin cloth pockets and folded openings need their
own shell construction rather than this solid subtraction.

### Use a native cutter for other Boolean constructions

Use Blender's Boolean modifier for a real socket, service recess or through-hole
when moving the cutter will make subsequent revisions easier. Keep a clear
wall thickness and inspect the opening from an oblique view; a dark mark on a
solid plate does not form a cavity. Use suitable closed cutter geometry and
inspect the resulting edges before adding bevels or optimizing the shell.

For an existing host and cutter, declare the cutter's purpose explicitly:

```python
housing = bpy.data.objects["Housing"]
cutter = bpy.data.objects["SocketCutter"]
cutter["refas_role"] = "construction"
cutter.hide_render = True
cutter.display_type = "WIRE"
socket = housing.modifiers.new("Socket", "BOOLEAN")
socket.operation = "DIFFERENCE"
socket.solver = "EXACT"
socket.object = cutter
```

Reuse the saved modifier and edit its cutter on subsequent runs. Keep sources
linked to the current scene and enabled in its active view layer; do not disable
or exclude their collection. Each source needs its own `hide_render` flag, even
inside a hidden collection, so diagnostic views preserve the same separation.
Only meshes can carry the construction role. Unmarked hidden asset geometry
still fails rather than disappearing from delivery. A construction mesh may
parent a deliverable only through the explicit [native surface mount](production-assemblies.md#mount-rigid-details-on-the-actual-surface).

Protect neighboring components and unchanged sources by exact name. A host's
evaluated shape changes when its cutter changes, so do not protect the intended
host against that edit. Native `.blend` revisions keep source meshes and their
dependencies; `inspect --object SocketCutter` can still observe the source.
Asset surface counts and automatic framing exclude construction surfaces.

For a static delivery, the existing exporter evaluates all final meshes before
changing its temporary export state, then omits construction meshes from GLB.
The saved `.blend` remains editable. Animated source-driven deformation needs
deliberate baking or rebuilding and consumer playback verification; exporting
one evaluated frame does not bake that motion.

## Engrave a path on the form

`from mesh_form import engrave_path` builds a round-section cutter from
world-space `points` and a positive `radius`, then retains a DIFFERENCE Boolean.
Choose the path from the actual surface. Position its center so its cross-section
intersects the solid to the intended depth; it does not automatically project
the path onto the host. Use `cyclic=True` for a closed outline.

```python
from mesh_form import engrave_path

# Example on a locally flat top at z=0.55: the tube intersects the surface.
engrave_path(body, 'PanelGroove',
             points=[(-0.8, -0.3, 0.54), (0.3, -0.3, 0.54),
                     (0.55, -0.1, 0.54)], radius=0.035)
```

For a curved host, sample or deliberately author points on that surface, with
consistent inward depth. A separate raised ornament can instead use a prepared
solid with UNION. Keep a removable ornament separate and use the mounting
guide when it must follow later host edits.

Reusing the path operation name updates its retained cutter. Its source mesh
stays editable and follows the target transform. Inspect groove corners,
remaining thickness and nearby openings. The helper neither recognizes a
pattern from an image nor certifies minimum wall thickness. Use a different
native technique when a round cutter does not express the desired section.

## Shape cables and trim with native curves

Use classic Blender `CURVE` objects when a routed centerline and cross-section
make the next edit simpler. Keep Bezier handles or POLY/NURBS controls, point
radius and tilt editable in native revisions. Adjust only the responsible span;
preserve connection endpoints and inspect the evaluated surface at bends and
near neighboring parts. More spline samples do not correct a poorly routed path.

Use native `run`, exact-name `--protect-object` guards and temporary `inspect`
queries as for meshes. Set `render_resolution_u` to `0` to reuse viewport
resolution, or match every non-POLY spline's `resolution_u`. Inspect intermediate poses when controls or shape keys animate;
native preservation does not establish that the motion will survive conversion.
Follow the [topology guide](production-topology.md#keep-curve-controls-until-mesh-delivery)
for explicit mesh conversion and the required motion checks before GLB delivery.

## Paint a surface finish on the host

A chip that exposes primer can change color and roughness while leaving the
plate's edge and depth continuous. Use the host's existing UVs and a packed
image for marks of this kind. Trace specific chips in the reference when
visible. Keep deep damage, openings and part returns on the cage. Compare
the coated and neutral material at the intended screen size before repeating
detail across every link. An image already carrying the finish may suffice.

For example, paint the exposed primer into a chosen region of a color atlas
already linked to the model. The same outline can write roughness or metallic
values into an appropriate data map. Coordinates are normalized Blender UVs,
with the origin at bottom left. RGBA brush colors use the image's working
space. Convert sRGB swatches before assigning them directly to linear shader
inputs. The brush alpha controls coverage and the existing image alpha stays
intact. Pack the finished image before native save and GLB export.

```python
from surface_finish import paint_uv_polygons

atlas = bpy.data.images["Coating"]
edge = [(.22,.41), (.34,.42), (.30,.435), (.27,.432), (.24,.448)]
paint_uv_polygons(atlas, [(edge, (.28,.14,.045,1.0))])
atlas.pack()
```

Stacked, tiled, or mirrored UVs share every painted mark. A unique scratch
needs a separate island or atlas region; an overlapping shared trim can
carry a repeating finish. For marks crossing an island seam, paint the
corresponding outlines on both islands. Leave padding for texture filtering.
