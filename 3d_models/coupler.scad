// =============================================================
// coupler.scad - short tube that joins two body sections
// =============================================================
// Slides into the ID of the body tubes above and below it. Bolted
// through the body wall with M3 socket screws (4 per end). Print
// 2-3 of these (parachute bay <-> e-bay <-> fin can, etc — the
// e-bay already has integrated couplers, so typically you only
// need couplers between the parachute bay and the e-bay's upper
// coupler if more length is wanted).
// Print orientation: vertical, on either end.
// =============================================================

include <params.scad>;

cp_length       = coupler_length;            // 40 mm
cp_od           = coupler_od;                // 71.8 mm
cp_id           = coupler_id;                // 67.8 mm

bolt_count      = 4;                         // around the circumference
bolt_z_offset   = 8;                         // from each end

module coupler() {
    difference() {
        cylinder(h = cp_length, d = cp_od);
        // Hollow centre
        translate([0, 0, -1])
            cylinder(h = cp_length + 2, d = cp_id);
        // Two rings of M3 clearance holes (one near each end)
        for (z = [bolt_z_offset, cp_length - bolt_z_offset])
            for (i = [0 : bolt_count - 1])
                rotate([0, 0, i * 360 / bolt_count + 45])
                    translate([0, 0, z])
                        rotate([0, 90, 0])
                            cylinder(h = cp_od + 2,
                                     d = m3_clearance,
                                     center = true);
        // Lead-in chamfers at both ends
        for (z = [0, cp_length])
            translate([0, 0, z])
                rotate_extrude()
                    translate([cp_od / 2 - chamfer, 0])
                        polygon([[0, 0],
                                 [chamfer, 0],
                                 [chamfer, z == 0 ? chamfer : -chamfer]]);
    }
}

coupler();
