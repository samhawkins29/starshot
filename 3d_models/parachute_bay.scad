// =============================================================
// parachute_bay.scad - 150 mm open tube section for the chute
// =============================================================
// Open at both ends (couplers from the e-bay below and the
// nose-cone shoulder above slide in). Shear pin holes near the
// top hold the nose cone on until the deployment charge fires.
// Print orientation: vertical, on either end.
// =============================================================

include <params.scad>;

pb_length        = 150;
shear_pin_d      = 2.5;          // for #2-56 nylon shear pins
shear_pin_count  = 3;            // around the circumference at the top
shear_pin_z      = 15;           // distance below the top edge

// Internal guide rails — small ribs along the inside that keep
// the parachute from snagging on coupler edges or shear-pin holes.
rail_count       = 4;
rail_height      = 3;            // protrudes inward from the wall
rail_width       = 3;
rail_inset       = 10;           // start above bottom and end below top

module body_section(length) {
    difference() {
        cylinder(h = length, d = body_od);
        translate([0, 0, -1])
            cylinder(h = length + 2, d = body_id);
    }
}

module guide_rails() {
    // Offset by half a step so rails sit between fin slots above/below
    rail_step = 360 / rail_count;
    for (i = [0 : rail_count - 1])
        rotate([0, 0, i * rail_step + rail_step / 2])
            translate([body_id / 2 - rail_height,
                       -rail_width / 2,
                       rail_inset])
                cube([rail_height,
                      rail_width,
                      pb_length - 2 * rail_inset]);
}

module shear_pin_holes() {
    for (i = [0 : shear_pin_count - 1])
        rotate([0, 0, i * 360 / shear_pin_count])
            translate([0, 0, pb_length - shear_pin_z])
                rotate([0, 90, 0])
                    cylinder(h = body_od + 2,
                             d = shear_pin_d,
                             center = true);
}

module parachute_bay() {
    difference() {
        union() {
            body_section(pb_length);
            guide_rails();
        }
        shear_pin_holes();
    }
}

parachute_bay();
