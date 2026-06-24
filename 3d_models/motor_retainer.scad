// =============================================================
// motor_retainer.scad - friction-fit cap that holds the motor in
// =============================================================
// Slides over the aft end of the motor mount tube and clicks past
// the retainer lip on the MMT. The inner shoulder catches the back
// of the motor case so it cannot slide out. Two M3 set screws (or
// dabs of epoxy) lock it in place after the motor is loaded.
// Print orientation: open end up, on the closed face.
// =============================================================

include <params.scad>;

ret_height       = 18;
ret_wall         = 3;
ret_id           = mmt_od + slip;             // 33.8 — slides over MMT
ret_od           = ret_id + 2 * ret_wall;     // outer diameter
ret_lip_t        = 4;                         // retaining shoulder thickness
nozzle_clear_d   = 26;                        // < motor_od to retain motor

// Knurl grooves around the outside for grip
knurl_count      = 24;
knurl_d          = 1.5;

// Set screws to lock onto the MMT after motor is loaded
set_screw_count  = 2;
set_screw_z      = ret_height - 5;

module knurls() {
    for (i = [0 : knurl_count - 1])
        rotate([0, 0, i * 360 / knurl_count])
            translate([ret_od / 2, 0, ret_height / 2])
                cylinder(h = ret_height + 2,
                         d = knurl_d,
                         center = true);
}

module set_screw_holes() {
    for (i = [0 : set_screw_count - 1])
        rotate([0, 0, i * 360 / set_screw_count])
            translate([0, 0, set_screw_z])
                rotate([0, 90, 0])
                    cylinder(h = ret_od + 2,
                             d = m3_tap,
                             center = true);
}

module motor_retainer() {
    difference() {
        cylinder(h = ret_height, d = ret_od);

        // Inner cavity that slips over the MMT
        translate([0, 0, ret_lip_t])
            cylinder(h = ret_height, d = ret_id);

        // Nozzle exit hole through the retaining shoulder
        translate([0, 0, -1])
            cylinder(h = ret_lip_t + 2, d = nozzle_clear_d);

        // Knurl grooves
        knurls();

        // Set screw holes
        set_screw_holes();

        // Tiny chamfer on the lead-in for easier installation
        translate([0, 0, ret_height])
            rotate_extrude()
                translate([ret_id / 2, 0])
                    polygon([[0, 0], [chamfer, 0], [0, chamfer]]);
    }
}

motor_retainer();
