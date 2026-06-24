// =============================================================
// fin_can.scad - aft section: 3-fin can + boat tail + MMT
// =============================================================
// 200 mm aft section with through-the-wall fin slots (3, at
// 120 deg), an internal 29 mm motor mount tube, two centering
// rings, and a boat tail on the bottom 35 mm.
//
// Boat tail:
//   * outer frustum, 76 mm OD at the top -> 40 mm OD at the
//     nozzle exit, over 35 mm of axial length.
//   * inner cavity: motor-clearance hole (mmt_od + 0.5) for the
//     bottom 5 mm (this doubles as the aft closure / nozzle
//     bulkhead), then tapered up to body_id at the top of the
//     tail so the MMT has clearance.
//
// Why split? The 200 mm section + supports is taller than an HD2
// can print upright (256 mm Z, but our supports + brim push it
// over). We split longitudinally along a 30 deg plane between
// the fin slots (fins live at 0/120/240; seam at 30/210, > 30
// deg clear of every slot). Each half prints flat, with the
// seam face on the bed -- no supports needed.
//
// Render options at the bottom of this file:
//     part = "whole"   - the assembled fin can (for visualization)
//     part = "half_a"  - first half, oriented for printing
//     part = "half_b"  - second half, oriented for printing
// =============================================================

include <params.scad>;

// -------- fin can geometry --------
fc_length         = 200;

// Boat tail: bottom of the airframe
boat_tail_length  = 35;
boat_tail_exit_od = 40;

// Aft closure: integrated into the bottom of the boat tail. The
// motor nozzle exits through this hole.
aft_ring_h        = 5;
aft_ring_id       = mmt_od + 0.5;     // MMT slip-fit / motor exits

// Motor mount tube position (sits just above the aft closure)
mmt_z             = aft_ring_h;

// Centering rings — bond MMT to body wall. Both live in the
// straight body section (above the boat tail) where the inner
// diameter is constant body_id.
cring_h           = 4;
cring1_z          = boat_tail_length + 5;             // just above boat tail
cring2_z          = mmt_z + mmt_length - cring_h - 5; // near top of MMT

// Through-wall fin slots — trailing edge sits at the top of the
// boat tail so the boat tail isn't broken by the slot.
fin_slot_z        = boat_tail_length;
fin_slot_length   = fin_root_chord;

// Seam and split parameters. 30 deg keeps the seam between fin
// slots: fins at 0/120/240, seam plane at 30/210, every fin is
// at least 30 deg from the nearest seam endpoint.
seam_angle        = 30;
seam_eps          = 0.01;

// External bolt flanges along the seam — kept above the boat
// tail so they sit on the cylindrical body, not the taper.
flange_w          = 12;
flange_t          = 6;
flange_h          = 14;
bolt_z_positions  = [50, 100, 150, 185];

// -------- primitives --------
module body_tube(length) {
    difference() {
        cylinder(h = length, d = body_od);
        translate([0, 0, -1])
            cylinder(h = length + 2, d = body_id);
    }
}

// Boat tail with integrated aft closure: a solid frustum on the
// outside, with a small motor-clearance bore for the bottom
// aft_ring_h, then opening up to body_id for the rest of the tail.
module boat_tail() {
    difference() {
        cylinder(h = boat_tail_length,
                 d1 = boat_tail_exit_od,
                 d2 = body_od);
        // Motor exit / aft closure bore
        translate([0, 0, -1])
            cylinder(h = aft_ring_h + 1, d = aft_ring_id);
        // Inner cavity tapers up to body_id above the closure
        translate([0, 0, aft_ring_h])
            cylinder(h = boat_tail_length - aft_ring_h + 1,
                     d1 = aft_ring_id,
                     d2 = body_id);
    }
}

module motor_mount() {
    translate([0, 0, mmt_z])
        difference() {
            cylinder(h = mmt_length, d = mmt_od);
            translate([0, 0, -1])
                cylinder(h = mmt_length + 2, d = mmt_id);
        }
}

module centering_ring(z) {
    translate([0, 0, z])
        difference() {
            cylinder(h = cring_h, d = body_id);
            translate([0, 0, -1])
                cylinder(h = cring_h + 2, d = mmt_od);
        }
}

// Through-wall fin slot, oriented along the rocket axis (Z)
module fin_slot(angle) {
    rotate([0, 0, angle])
        translate([0, -fin_slot_w / 2, fin_slot_z])
            cube([body_od / 2 + 1, fin_slot_w, fin_slot_length]);
}

// External flanges that span the seam, with M3 bolt holes
module seam_flanges() {
    rotate([0, 0, seam_angle])
        for (z = bolt_z_positions)
            translate([body_od / 2 - 1,
                       -flange_t / 2,
                       z - flange_h / 2])
                difference() {
                    cube([flange_w, flange_t, flange_h]);
                    // Bolt clearance hole through both halves
                    translate([flange_w - 5, -1, flange_h / 2])
                        rotate([-90, 0, 0])
                            cylinder(h = flange_t + 2, d = m3_clearance);
                    // Countersink for socket head on one side
                    translate([flange_w - 5,
                               flange_t - m3_head_h,
                               flange_h / 2])
                        rotate([-90, 0, 0])
                            cylinder(h = m3_head_h + 1, d = m3_head_d);
                }
}

// -------- complete (un-split) fin can --------
module fin_can_whole() {
    union() {
        // Boat tail at the bottom
        boat_tail();
        // Body shell with fin slots cut through, sitting on the boat tail
        difference() {
            translate([0, 0, boat_tail_length])
                body_tube(fc_length - boat_tail_length);
            for (i = [0 : fin_count - 1])
                fin_slot(i * 360 / fin_count);
        }
        motor_mount();
        centering_ring(cring1_z);
        centering_ring(cring2_z);
        seam_flanges();
    }
}

// -------- splitting --------
// Half A keeps the +Y side of the seam plane, half B the -Y side.
module half_clip(positive = true) {
    rotate([0, 0, seam_angle])
        translate([-body_od,
                   positive ? seam_eps : -body_od - seam_eps,
                   -10])
            cube([2 * body_od, body_od, fc_length + 20]);
}

module fin_can_half(positive = true) {
    intersection() {
        fin_can_whole();
        half_clip(positive);
    }
}

// Lay a half flat for printing: rotate so its seam face is on the bed.
// The seam plane is at angle 'seam_angle' around Z. After splitting,
// the flat face lies in that plane. Rotate around the Z-axis by
// -seam_angle so the seam face is parallel to the X axis, then rotate
// 90 deg around X so the flat face lies on the bed (+/-Y down).
module half_for_printing(positive = true) {
    rotate([positive ? 90 : -90, 0, 0])
        rotate([0, 0, -seam_angle])
            fin_can_half(positive);
}

// -------- render --------
part = "half_a";   // "whole" | "half_a" | "half_b"

if (part == "whole")        fin_can_whole();
else if (part == "half_a")  half_for_printing(true);
else if (part == "half_b")  half_for_printing(false);
