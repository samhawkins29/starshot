// =============================================================
// launch_lug.scad - rail button for a 1010 launch rail (print 2)
// =============================================================
// Standard "1010" rail button: a small puck with a head, shaft and
// curved base that bonds to the body tube exterior with epoxy.
// The head slides inside the rail's T-slot; the shaft fits the
// slot opening. Two of these go on the rocket, one near the nose
// and one near the fins, on the same side.
// Print orientation: head down on the bed (so the curved base
// faces up and overhangs are minimal).
// =============================================================

include <params.scad>;

// 1010 (10 mm) rail dimensions — generic, fits common 1010 extrusion
head_d        = 12;         // captured inside the T-slot
head_h        = 3;
shaft_d       = 6.4;        // fits the 6.5 mm slot opening
shaft_h       = 4;          // slot wall thickness
base_l        = 16;         // along rocket axis
base_w        = 14;         // across (chord on the body)
base_t        = 3;          // base thickness above body OD

module rail_button() {
    // Curved base — concave underside matches body OD so it sits
    // flush against the airframe.
    difference() {
        translate([-base_l / 2, -base_w / 2, 0])
            cube([base_l, base_w, base_t]);

        // Body cylinder lifted slightly so the carve produces a
        // shallow concave underside (an epoxy gap of ~0.5 mm at
        // centre). Axis aligned with the rocket length (X here).
        translate([0, 0, -body_od / 2 + 0.5])
            rotate([0, 90, 0])
                cylinder(h = base_l + 2,
                         d = body_od,
                         center = true);
    }

    // Shaft
    translate([0, 0, base_t])
        cylinder(h = shaft_h, d = shaft_d);

    // Head
    translate([0, 0, base_t + shaft_h])
        cylinder(h = head_h, d = head_d);
}

rail_button();
