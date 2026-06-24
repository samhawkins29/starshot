"""
generate_3mf.py - build all Starshot rocket parts as .3mf files.

Mirrors the geometry defined in the .scad sources but produced
via trimesh + manifold3d so it runs without OpenSCAD installed.

Output: ./3mf/*.3mf  (Bambu Studio loads these directly)

Durability redesign (HD2 teardown — parts split horizontally,
i.e. layer delamination, NOT lengthwise splitting):
  - PLA Aero walls 2.5 -> 3.0 mm (more bonded surface area per layer)
  - ASA walls 2.0 -> 2.5 mm
  - Fins 3 -> 4 mm
  - Longitudinal (vertical) ribs inside body tubes — these run along Z
    and bridge across layers, dramatically improving inter-layer bond
    strength and resistance to horizontal delamination.
    (Earlier draft used circumferential ring ribs; those help against
    lengthwise splits, which isn't this failure mode.)
  - Coupler shoulder length 30 -> 40 mm
  - Coupler cross-ribs + alignment pins for crush resistance under bolt load
  - 1 mm chamfers on join edges to lower stress concentrations
  - Slicer recommendation (not a model fix): print at +5-10 C for better
    layer fusion.
"""

import os
import math
import numpy as np
import trimesh
from trimesh.creation import cylinder, box, extrude_polygon, revolve
from shapely.geometry import Polygon

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "3mf")
os.makedirs(OUT_DIR, exist_ok=True)

# ---------------- shared params ----------------
# Material assignment per part (drives wall_thickness):
#   PLA Aero (Bambu Lab) — wall_thickness = 3.0 mm:
#     nose_cone, electronics_bay, electronics_bay_cover,
#     parachute_bay, coupler, launch_lug
#   ASA — wall_thickness = 2.5 mm:
#     fin_can_half_a, fin_can_half_b, fin, motor_retainer
WALL_PLA = 3.0
WALL_ASA = 2.5

MATERIAL = {
    "nose_cone.3mf":              "PLA Aero",
    "electronics_bay.3mf":        "PLA Aero",
    "electronics_bay_cover.3mf":  "PLA Aero",
    "parachute_bay.3mf":          "PLA Aero",
    "coupler.3mf":                "PLA Aero",
    "launch_lug.3mf":             "PLA Aero",
    "fin.3mf":                    "ASA",
    "motor_retainer.3mf":         "ASA",
    "fin_can_half_a.3mf":         "ASA",
    "fin_can_half_b.3mf":         "ASA",
}

body_od = 76.0  # external rocket OD, fixed across both materials
# body_id depends on per-part wall thickness:
body_id_pla = body_od - 2 * WALL_PLA   # 70.0 — PLA Aero body sections
body_id_asa = body_od - 2 * WALL_ASA   # 71.0 — ASA fin can section

mmt_id = 29.4
mmt_od = 33.4
mmt_length = 130.0

tol = 0.2
slip = 0.4

# Couplers/shoulders are PLA Aero and must slip into the tightest body ID
# (PLA Aero, 70 mm). They are a slightly looser fit in the ASA fin can.
coupler_od = body_id_pla - tol           # 69.8
coupler_id = coupler_od - 2 * WALL_PLA   # 63.8
coupler_length = 40.0
coupler_overlap = 40.0   # was 30; longer shoulders -> more glue surface

m3_clearance = 3.4
m3_tap = 2.6

fin_root_chord = 100.0
fin_tip_chord = 30.0
fin_span = 70.0
fin_sweep = 30.0
fin_thickness = 4.0     # was 3; thicker fins survive landing impacts
fin_count = 3
fin_slot_w = fin_thickness + 2 * tol
fin_tab_depth = (body_od - mmt_od) / 2 + 1

# Longitudinal rib geometry (the durability fix). Ribs run the full length
# of each body tube, parallel to Z, so they cross every print layer and
# force the slicer to bridge each layer to the rib — which is exactly the
# inter-layer bond that's failing in delamination.
RIB_W = 2.0       # tangential width of each rib
RIB_DEPTH = 2.0   # radial protrusion inward from the inner wall
RIB_ANGLES = (45.0, 135.0, 225.0, 315.0)  # 4 ribs, 90 deg apart, offset
                                          # 45 deg to clear hatch (e-bay)
                                          # and fin slots (fin can)

# Alignment pin geometry on coupler +Z face.
PIN_D = 3.0
PIN_H = 5.0
PIN_COUNT = 3

CHAMFER = 1.0

SECTIONS = 96   # cylinder smoothness — must be >= 64


# ---------------- helpers ----------------
def tube(outer_d, inner_d, height, sections=SECTIONS):
    """Hollow cylinder along +Z, base at z=0."""
    outer = cylinder(radius=outer_d / 2, height=height, sections=sections)
    outer.apply_translation([0, 0, height / 2])
    if inner_d <= 0:
        return outer
    inner = cylinder(radius=inner_d / 2, height=height + 2, sections=sections)
    inner.apply_translation([0, 0, height / 2])
    return trimesh.boolean.difference([outer, inner])


def solid_cyl(d, height, sections=SECTIONS):
    c = cylinder(radius=d / 2, height=height, sections=sections)
    c.apply_translation([0, 0, height / 2])
    return c


def vertical_ribs(z_start, z_end, body_id, rib_w=RIB_W, rib_depth=RIB_DEPTH,
                  angles=RIB_ANGLES):
    """List of longitudinal ribs hugging the inside of a tube of inner
    diameter `body_id`, between z=z_start and z=z_end.

    Each rib is `rib_w` tangentially x `rib_depth` radially, and its outer
    face is set 0.05 mm inside the wall material so the boolean union with
    the host tube is clean (no coincident surface).
    """
    length = z_end - z_start
    if length <= 0:
        return []
    z_center = (z_start + z_end) / 2
    eps = 0.1
    rad_ext = rib_depth + eps          # slight overshoot into the wall
    x_center = body_id / 2 - rib_depth / 2 + eps / 2
    ribs = []
    for ang in angles:
        rib = box(extents=[rad_ext, rib_w, length])
        rib.apply_translation([x_center, 0, z_center])
        rib.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(ang), [0, 0, 1]))
        ribs.append(rib)
    return ribs


def frustum(d_bot, d_top, height, sections=SECTIONS):
    """Solid truncated cone, base at z=0."""
    angles = np.linspace(0, 2 * np.pi, sections, endpoint=False)
    r_bot = d_bot / 2
    r_top = d_top / 2
    bot = np.column_stack([r_bot * np.cos(angles), r_bot * np.sin(angles),
                           np.zeros_like(angles)])
    top = np.column_stack([r_top * np.cos(angles), r_top * np.sin(angles),
                           np.full_like(angles, height)])
    verts = np.vstack([bot, top, [[0, 0, 0]], [[0, 0, height]]])
    n = sections
    bot_center = 2 * n
    top_center = 2 * n + 1
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append([i, j, n + j])
        faces.append([i, n + j, n + i])
        faces.append([bot_center, j, i])
        faces.append([top_center, n + i, n + j])
    m = trimesh.Trimesh(vertices=verts, faces=np.array(faces), process=True)
    m.fix_normals()
    return m


def edge_chamfer_cutter(d_outer, cham=CHAMFER, sections=SECTIONS):
    """A revolve-of-triangle cutter that, when subtracted from a tube's
    outer-bottom corner at z=0, leaves a 45 deg chamfer of size `cham`.

    Translate to the desired z to chamfer that face; flip in Z to chamfer
    a top edge. Inner radius is d_outer/2 - cham, outer radius is d_outer/2.
    """
    outer = solid_cyl(d_outer + 0.2, cham, sections=sections)
    inner_cone = frustum(d_outer - 2 * cham, d_outer + 0.4, cham,
                         sections=sections)
    return trimesh.boolean.difference([outer, inner_cone])


def cyl_along_y(d, length, sections=SECTIONS):
    """Cylinder centered at origin, axis along Y."""
    c = cylinder(radius=d / 2, height=length, sections=sections)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2,
                                                              [1, 0, 0]))
    return c


def cyl_along_x(d, length, sections=SECTIONS):
    c = cylinder(radius=d / 2, height=length, sections=sections)
    c.apply_transform(trimesh.transformations.rotation_matrix(np.pi / 2,
                                                              [0, 1, 0]))
    return c


def export(mesh, name):
    path = os.path.join(OUT_DIR, name)
    mesh.export(path)
    mat = MATERIAL.get(name, "?")
    print(f"  wrote {name}  ({os.path.getsize(path) / 1024:.1f} KB,"
          f" {len(mesh.faces)} tris)  [{mat}]")


# ---------------- 1) NOSE CONE (Von Karman, hollow) ----------------
def vk_radius(z, L, R):
    # z: 0 at base, L at tip
    arg = max(-1.0, min(1.0, 2.0 * z / L - 1.0))
    t = math.acos(arg)
    return (R / math.sqrt(math.pi)) * math.sqrt(t - math.sin(2 * t) / 2.0)


def vk_profile_solid(L, R, segments=96):
    """Solid of revolution from 2D polygon — base at z=0."""
    pts = [(0.0, 0.0)]
    for i in range(segments + 1):
        z = i * L / segments
        r = vk_radius(z, L, R) if i > 0 else 0.0
        pts.append((max(r, 0.001), z))
    pts.append((0.0, L))
    poly = Polygon(pts)
    return revolve(linestring=np.array(poly.exterior.coords), sections=SECTIONS)


def make_nose_cone():
    # PLA Aero. Shoulder is the failure point: thicker wall (4mm), a
    # gentler step that acts as an external fillet, and a solid
    # reinforcement band at the base of the ogive cavity.
    nose_length = 180.0
    nose_base_r = body_od / 2
    nose_wall = WALL_PLA          # 3 mm wall through the ogive
    shoulder_wall = 4.0           # 4 mm wall at the shoulder
    shoulder_length = 40.0        # explicit; engages the body tube fully
    shoulder_od = body_id_pla - tol
    step_height = 3.0             # widened from 1mm — gentler external
                                  # taper acts as a fillet at the
                                  # ogive-to-shoulder transition
    base_reinforce_h = 3.0        # solid band of extra material at the
                                  # base of the cone interior — stress
                                  # relief lip at the joint
    eyelet_d = 4.0
    eyelet_z_below = 25.0

    # outer assembly
    shoulder = solid_cyl(shoulder_od, shoulder_length)
    step = frustum(shoulder_od, body_od, step_height)
    step.apply_translation([0, 0, shoulder_length])
    nose_outer = vk_profile_solid(nose_length, nose_base_r)
    nose_outer.apply_translation([0, 0, shoulder_length + step_height])
    outer = trimesh.boolean.union([shoulder, step, nose_outer])

    # cavities
    shoulder_hole = solid_cyl(shoulder_od - 2 * shoulder_wall,
                              shoulder_length + 2)
    shoulder_hole.apply_translation([0, 0, -1])

    # Inner ogive cavity — shifted up by base_reinforce_h so a solid
    # band of material remains between the shoulder bore and the ogive
    # cavity, and shortened in z so the tip wall thickness is preserved.
    inner_nose = vk_profile_solid(nose_length, nose_base_r)
    sx = (nose_base_r - nose_wall) / nose_base_r
    sz = (nose_length - nose_wall - base_reinforce_h) / nose_length
    inner_nose.apply_transform(np.diag([sx, sx, sz, 1.0]))
    inner_nose.apply_translation([
        0, 0, shoulder_length + step_height + base_reinforce_h
    ])

    eyelet = cyl_along_y(eyelet_d, body_od + 10)
    eyelet.apply_translation([
        0, 0, shoulder_length + step_height + nose_length - eyelet_z_below
    ])

    nose = trimesh.boolean.difference([outer, shoulder_hole, inner_nose, eyelet])
    return nose


# ---------------- 2) ELECTRONICS BAY ----------------
def make_electronics_bay():
    # PLA Aero
    wall_thickness = WALL_PLA
    bay_length = 200.0
    hatch_w, hatch_h, hatch_z, hatch_lip = 50.0, 36.0, 110.0, 3.0
    chamfer_h = CHAMFER

    parts = []

    # lower coupler shoulder (z = 0 .. coupler_overlap+1)
    parts.append(tube(coupler_od, coupler_id, coupler_overlap + 1))

    # body section
    body = tube(body_od, body_id_pla, bay_length)
    body.apply_translation([0, 0, coupler_overlap])
    parts.append(body)

    # upper coupler shoulder
    upper = tube(coupler_od, coupler_id, coupler_overlap + 1)
    upper.apply_translation([0, 0, coupler_overlap + bay_length - 1])
    parts.append(upper)

    # 1mm chamfer at lower coupler -> body OD step
    cham_low = frustum(coupler_od, body_od, chamfer_h)
    cham_low.apply_translation([0, 0, coupler_overlap - chamfer_h])
    parts.append(cham_low)

    # 1mm chamfer at body -> upper coupler OD step
    cham_high = frustum(body_od, coupler_od, chamfer_h)
    cham_high.apply_translation([0, 0, coupler_overlap + bay_length])
    parts.append(cham_high)

    # 4 longitudinal ribs running the full length of the body section.
    # Angles 45/135/225/315 deg — offset so no rib lines up with the
    # hatch (which sits on the +Y axis).
    parts.extend(vertical_ribs(coupler_overlap,
                               coupler_overlap + bay_length,
                               body_id_pla))

    bay = trimesh.boolean.union(parts)

    # hatch pocket — outer cut through body wall
    outer = box(extents=[hatch_h, wall_thickness + hatch_lip + 1, hatch_w])
    y_center = (body_od / 2 - wall_thickness - hatch_lip + body_od / 2 + 1) / 2
    outer.apply_translation([0, y_center, coupler_overlap + hatch_z])

    inner = box(extents=[hatch_h - 2 * hatch_lip,
                         body_od / 2 - wall_thickness - hatch_lip + 1,
                         hatch_w - 2 * hatch_lip])
    yi_center = (body_od / 2 - wall_thickness - hatch_lip + 1) / 2
    inner.apply_translation([0, yi_center, coupler_overlap + hatch_z])

    bay = trimesh.boolean.difference([bay, outer, inner])
    return bay


def make_hatch_cover():
    # PLA Aero (matches electronics bay). The cover overlaps the hatch
    # edges by `overlap` mm on each side and has an inward lip that
    # drops into the cutout for alignment.
    hatch_w, hatch_h = 50.0, 36.0
    hatch_clear = 0.3
    overlap = 2.0                 # cover extends past hatch on each side
    cover_t = WALL_PLA            # 3 mm (>= 2 mm requirement)
    lip_t = 1.0                   # inward alignment lip thickness

    # Outer plate dimensions (cover overlaps the cutout)
    cw = hatch_w + 2 * overlap    # 54 mm along Z
    ch = hatch_h + 2 * overlap    # 40 mm chord along Y

    # Lip dimensions (fits inside the cutout with clearance)
    lip_cw = hatch_w - 2 * hatch_clear
    lip_ch = hatch_h - 2 * hatch_clear

    # Curved outer plate matching body OD
    shell = tube(body_od, body_od - 2 * cover_t, cw)
    trim = box(extents=[cover_t + 1, ch, cw])
    trim.apply_translation([(body_od / 2 - cover_t - 0.1) + (cover_t + 1) / 2,
                            0, cw / 2])
    cover_outer = trimesh.boolean.intersection([shell, trim])

    # Inward alignment lip — a curved band protruding lip_t mm past the
    # cover's inner surface, sized to drop into the hatch opening.
    lip_shell = tube(body_od - 2 * cover_t,
                     body_od - 2 * (cover_t + lip_t),
                     lip_cw)
    lip_shell.apply_translation([0, 0, (cw - lip_cw) / 2])
    lip_trim = box(extents=[lip_t + 1, lip_ch, lip_cw])
    lip_trim.apply_translation([
        (body_od / 2 - cover_t - lip_t - 0.1) + (lip_t + 1) / 2,
        0,
        cw / 2,
    ])
    lip = trimesh.boolean.intersection([lip_shell, lip_trim])

    cover = trimesh.boolean.union([cover_outer, lip])

    # Finger-pull notch on the outer face
    notch = cyl_along_x(6.0, 2.0)
    notch.apply_translation([body_od / 2 + 0.5, 0, cw / 2])
    cover = trimesh.boolean.difference([cover, notch])
    return cover


# ---------------- 3) PARACHUTE BAY ----------------
def make_parachute_bay():
    # PLA Aero
    wall_thickness = WALL_PLA
    pb_length = 150.0
    shear_pin_d = 2.5
    shear_pin_count = 3
    shear_pin_z = 15.0

    body = tube(body_od, body_id_pla, pb_length)
    parts = [body]

    # 4 longitudinal ribs at 45/135/225/315 deg, full length. These also
    # serve as parachute pack guides (replacing the old 3x3 inset rails).
    # Shear pins at 0/120/240 deg clear all four rib angles by >=15 deg.
    parts.extend(vertical_ribs(0.0, pb_length, body_id_pla))

    bay = trimesh.boolean.union(parts)

    holes = []
    for i in range(shear_pin_count):
        h = cyl_along_x(shear_pin_d, body_od + 2)
        h.apply_translation([0, 0, pb_length - shear_pin_z])
        h.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(i * 360.0 / shear_pin_count), [0, 0, 1]))
        holes.append(h)
    bay = trimesh.boolean.difference([bay] + holes)
    return bay


# ---------------- 4) FIN CAN (whole + halves) ----------------
def make_fin_can_whole():
    # ASA
    wall_thickness = WALL_ASA
    fc_length = 200.0
    boat_tail_length = 35.0
    boat_tail_exit_od = 40.0
    aft_ring_h = 5.0
    aft_ring_id = mmt_od + 0.5
    mmt_z = aft_ring_h
    cring_h = 4.0
    cring1_z = boat_tail_length + 5.0
    cring2_z = mmt_z + mmt_length - cring_h - 5.0
    fin_slot_z = boat_tail_length
    flange_w, flange_t, flange_h = 12.0, 6.0, 14.0
    bolt_zs = [50.0, 100.0, 150.0, 185.0]
    seam_angle = 30.0

    # boat tail = frustum minus aft bore minus tapered cavity
    bt_outer = frustum(boat_tail_exit_od, body_od, boat_tail_length)
    aft_bore = solid_cyl(aft_ring_id, aft_ring_h + 1)
    aft_bore.apply_translation([0, 0, -1])
    inner_taper = frustum(aft_ring_id, body_id_asa, boat_tail_length - aft_ring_h + 1)
    inner_taper.apply_translation([0, 0, aft_ring_h])
    boat_tail = trimesh.boolean.difference([bt_outer, aft_bore, inner_taper])

    # body shell with fin slots
    body_section_h = fc_length - boat_tail_length
    body = tube(body_od, body_id_asa, body_section_h)
    body.apply_translation([0, 0, boat_tail_length])
    slots = []
    for i in range(fin_count):
        ang = i * 360.0 / fin_count
        slot = box(extents=[body_od / 2 + 1, fin_slot_w, fin_root_chord])
        slot.apply_translation([(body_od / 2 + 1) / 2, 0,
                                fin_slot_z + fin_root_chord / 2])
        slot.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(ang), [0, 0, 1]))
        slots.append(slot)
    body_with_slots = trimesh.boolean.difference([body] + slots)

    # motor mount tube
    mmt = tube(mmt_od, mmt_id, mmt_length)
    mmt.apply_translation([0, 0, mmt_z])

    # centering rings (already act as mid-tube bulkheads)
    def cring(z):
        r = tube(body_id_asa, mmt_od, cring_h)
        r.apply_translation([0, 0, z])
        return r

    cr1 = cring(cring1_z)
    cr2 = cring(cring2_z)

    # seam flanges with bolt holes
    flanges = []
    for z in bolt_zs:
        flange = box(extents=[flange_w, flange_t, flange_h])
        flange.apply_translation([(body_od / 2 - 1) + flange_w / 2, 0, z])
        hole = cyl_along_y(m3_clearance, flange_t + 2)
        hole.apply_translation([(body_od / 2 - 1) + flange_w - 5, 0, z])
        flange = trimesh.boolean.difference([flange, hole])
        flange.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(seam_angle), [0, 0, 1]))
        flanges.append(flange)

    # 4 longitudinal ribs running the full body section (above the boat
    # tail, below the top rim). Angles 45/135/225/315 deg clear the fin
    # slots at 0/120/240 deg by >=15 deg, and merge cleanly with the
    # centering rings where they cross.
    extras = vertical_ribs(boat_tail_length, fc_length, body_id_asa)

    whole = trimesh.boolean.union(
        [boat_tail, body_with_slots, mmt, cr1, cr2] + flanges + extras
    )
    return whole, seam_angle, fc_length


def make_fin_can_halves():
    whole, seam_angle, fc_length = make_fin_can_whole()

    def clip(positive):
        c = box(extents=[2 * body_od, body_od, fc_length + 20])
        if positive:
            y_min = 0.0
        else:
            y_min = -body_od
        c.apply_translation([0, y_min + body_od / 2, fc_length / 2])
        c.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(seam_angle), [0, 0, 1]))
        return c

    half_a = trimesh.boolean.intersection([whole.copy(), clip(True)])
    half_b = trimesh.boolean.intersection([whole.copy(), clip(False)])

    def lay(half, positive):
        h = half.copy()
        h.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(-seam_angle), [0, 0, 1]))
        h.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(90 if positive else -90), [1, 0, 0]))
        h.apply_translation([0, 0, -h.bounds[0][2]])
        return h

    return lay(half_a, True), lay(half_b, False)


# ---------------- 5) FIN ----------------
def make_fin():
    # ASA — solid fin (now 4 mm thick for impact resistance)
    sweep_offset = fin_span * math.tan(math.radians(fin_sweep))
    profile = Polygon([
        (0.0, 0.0),
        (fin_root_chord, 0.0),
        (sweep_offset + fin_tip_chord, fin_span),
        (sweep_offset, fin_span),
    ])
    fin = extrude_polygon(profile, fin_thickness)

    # root tab
    tab_poly = Polygon([
        (0.0, -fin_tab_depth),
        (fin_root_chord, -fin_tab_depth),
        (fin_root_chord, 0.0),
        (0.0, 0.0),
    ])
    tab = extrude_polygon(tab_poly, fin_thickness)

    return trimesh.boolean.union([fin, tab])


# ---------------- 6) COUPLER ----------------
def make_coupler():
    # PLA Aero — wall_thickness = WALL_PLA, baked into coupler_od/coupler_id
    cp_length = coupler_length
    bolt_count = 4
    bolt_z_offset = 8.0
    cross_h = 4.0   # axial extent of the cross-rib pair

    body = tube(coupler_od, coupler_id, cp_length)

    # Cross-rib pair: two perpendicular plates inside the coupler, each
    # spanning the full inner diameter, centered at the midpoint. Resists
    # crush when the coupler is bolted through.
    plate_x = box(extents=[coupler_id, RIB_W, cross_h])
    plate_x.apply_translation([0, 0, cp_length / 2])
    plate_y = box(extents=[RIB_W, coupler_id, cross_h])
    plate_y.apply_translation([0, 0, cp_length / 2])

    # Alignment pins on the +Z end face. They land on the wall midline so
    # they sit on solid material. Mate with matching holes in the adjacent
    # part for rotational indexing during glue-up.
    pin_r = (coupler_od + coupler_id) / 4
    pins = []
    for i in range(PIN_COUNT):
        p = solid_cyl(PIN_D, PIN_H)
        p.apply_translation([pin_r, 0, cp_length])
        p.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(i * 360.0 / PIN_COUNT), [0, 0, 1]))
        pins.append(p)

    coupler = trimesh.boolean.union([body, plate_x, plate_y] + pins)

    # 1 mm chamfers on outer edges at both ends (eases insertion and
    # reduces stress concentration where parts join).
    cham_bot = edge_chamfer_cutter(coupler_od)
    cham_top = edge_chamfer_cutter(coupler_od)
    cham_top.apply_transform(trimesh.transformations.rotation_matrix(
        math.pi, [1, 0, 0]))
    cham_top.apply_translation([0, 0, cp_length])
    coupler = trimesh.boolean.difference([coupler, cham_bot, cham_top])

    # bolt clearance holes (after chamfer/pin/rib unions so the holes go
    # through everything in their path)
    holes = []
    for z in (bolt_z_offset, cp_length - bolt_z_offset):
        for i in range(bolt_count):
            h = cyl_along_x(m3_clearance, coupler_od + 2)
            h.apply_translation([0, 0, z])
            h.apply_transform(trimesh.transformations.rotation_matrix(
                math.radians(i * 360.0 / bolt_count + 45), [0, 0, 1]))
            holes.append(h)
    return trimesh.boolean.difference([coupler] + holes)


# ---------------- 7) LAUNCH LUG (rail button) ----------------
def make_launch_lug():
    # PLA Aero — solid rail-button, no tube wall
    head_d, head_h = 12.0, 3.0
    shaft_d, shaft_h = 6.4, 4.0
    base_l, base_w, base_t = 16.0, 14.0, 3.0

    base = box(extents=[base_l, base_w, base_t])
    base.apply_translation([0, 0, base_t / 2])
    body_curve = cyl_along_x(body_od, base_l + 2)
    body_curve.apply_translation([0, 0, -body_od / 2 + 0.5])
    base = trimesh.boolean.difference([base, body_curve])

    shaft = solid_cyl(shaft_d, shaft_h)
    shaft.apply_translation([0, 0, base_t])

    head = solid_cyl(head_d, head_h)
    head.apply_translation([0, 0, base_t + shaft_h])

    return trimesh.boolean.union([base, shaft, head])


# ---------------- 8) MOTOR RETAINER ----------------
def make_motor_retainer():
    # ASA — uses ret_wall = 3.0 directly (thicker than body wall for
    # thread strength)
    ret_h = 18.0
    ret_wall = 3.0
    ret_id = mmt_od + slip
    ret_od = ret_id + 2 * ret_wall
    ret_lip_t = 4.0
    nozzle_clear_d = 26.0
    set_screw_count = 2
    set_screw_z = ret_h - 5.0

    body = solid_cyl(ret_od, ret_h)
    cavity = solid_cyl(ret_id, ret_h)
    cavity.apply_translation([0, 0, ret_lip_t])
    nozzle = solid_cyl(nozzle_clear_d, ret_lip_t + 2)
    nozzle.apply_translation([0, 0, -1])

    cuts = [cavity, nozzle]
    for i in range(set_screw_count):
        h = cyl_along_x(m3_tap, ret_od + 2)
        h.apply_translation([0, 0, set_screw_z])
        h.apply_transform(trimesh.transformations.rotation_matrix(
            math.radians(i * 360.0 / set_screw_count), [0, 0, 1]))
        cuts.append(h)

    return trimesh.boolean.difference([body] + cuts)


# ---------------- main ----------------
PARTS = [
    ("nose_cone.3mf",             make_nose_cone),
    ("electronics_bay.3mf",       make_electronics_bay),
    ("electronics_bay_cover.3mf", make_hatch_cover),
    ("parachute_bay.3mf",         make_parachute_bay),
    ("fin.3mf",                   make_fin),
    ("coupler.3mf",               make_coupler),
    ("launch_lug.3mf",            make_launch_lug),
    ("motor_retainer.3mf",        make_motor_retainer),
]


def main():
    print(f"Output: {OUT_DIR}")
    print(f"Walls: PLA Aero={WALL_PLA}mm, ASA={WALL_ASA}mm, "
          f"fin={fin_thickness}mm, coupler shoulder={coupler_overlap}mm")
    print(f"Ribs: longitudinal, {RIB_W}mm wide x {RIB_DEPTH}mm deep, "
          f"4 ribs at {RIB_ANGLES} deg, sections={SECTIONS}")
    print()

    for name, fn in PARTS:
        mat = MATERIAL.get(name, "?")
        print(f"[build] {name}  [{mat}]")
        try:
            mesh = fn()
            export(mesh, name)
        except Exception as e:
            print(f"  FAILED: {e}")

    print("[build] fin_can halves  [ASA]")
    try:
        a, b = make_fin_can_halves()
        export(a, "fin_can_half_a.3mf")
        export(b, "fin_can_half_b.3mf")
    except Exception as e:
        print(f"  FAILED: {e}")

    print("\n--- Output files ---")
    out_files = sorted(f for f in os.listdir(OUT_DIR) if f.endswith(".3mf"))
    for f in out_files:
        size_kb = os.path.getsize(os.path.join(OUT_DIR, f)) / 1024
        mat = MATERIAL.get(f, "?")
        print(f"  {f:<32}  {size_kb:>7.1f} KB   [{mat}]")
    print(f"\n{len(out_files)} files written to {OUT_DIR}")


if __name__ == "__main__":
    main()
