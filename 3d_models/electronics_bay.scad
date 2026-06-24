// =============================================================
// electronics_bay.scad - mid-section housing for the flight computer
// =============================================================
// 200 mm body section with integrated couplers extending out each end.
// Internal shelf with M3 standoffs for an ESP32 dev board.
// Side hatch with friction-fit cover (set render = "cover" to print
// the cover separately, on its outer face on the bed).
// Print orientation: vertical, on the lower coupler ring.
// =============================================================

include <params.scad>;

// Choose what to render: "bay" or "cover"
render = "bay";

// -------- bay geometry --------
bay_length      = 200;       // body section length (couplers extend beyond)
shelf_thickness = 3;
shelf_z         = 70;        // shelf height above bottom of body section

// ESP32 DevKit standoff pattern (22 mm x 44 mm typical)
esp_hole_x      = 22;
esp_hole_y      = 44;
standoff_h      = 5;
standoff_od     = 6;

// Side access hatch (rectangular)
hatch_w         = 50;        // along the rocket axis
hatch_h         = 36;        // around the circumference (chord)
hatch_z         = 110;       // height of hatch center
hatch_lip       = 3;         // inner lip the cover sits against
hatch_clear     = 0.3;       // clearance for the cover

// Wiring pass-throughs in the shelf
wire_hole_d     = 8;

// -------- modules --------
module body_section(length) {
    difference() {
        cylinder(h = length, d = body_od);
        translate([0, 0, -1])
            cylinder(h = length + 2, d = body_id);
    }
}

module integrated_coupler(length) {
    difference() {
        cylinder(h = length, d = coupler_od);
        translate([0, 0, -1])
            cylinder(h = length + 2, d = coupler_id);
    }
}

// Solid disc clipped to body ID, used as the electronics shelf
module shelf() {
    translate([0, 0, shelf_z])
        difference() {
            cylinder(h = shelf_thickness, d = body_id);
            // Wiring holes
            translate([20, 0, -1])
                cylinder(h = shelf_thickness + 2, d = wire_hole_d);
            translate([-20, 0, -1])
                cylinder(h = shelf_thickness + 2, d = wire_hole_d);
        }
}

module standoffs() {
    for (sx = [-esp_hole_x / 2, esp_hole_x / 2])
        for (sy = [-esp_hole_y / 2, esp_hole_y / 2])
            translate([sx, sy, shelf_z + shelf_thickness])
                difference() {
                    cylinder(h = standoff_h, d = standoff_od);
                    translate([0, 0, -0.1])
                        cylinder(h = standoff_h + 1, d = m3_tap);
                }
}

// Hatch opening: cuts a window through the body wall, with an
// inner lip the cover rests against.
module hatch_pocket() {
    // Outer cut — full opening through the wall
    translate([0, 0, hatch_z])
        rotate([90, 0, 0])
            translate([0, 0, body_od / 2 - wall_thickness - hatch_lip])
                linear_extrude(height = wall_thickness + hatch_lip + 1)
                    square([hatch_w, hatch_h], center = true);
    // Inner cut — slightly smaller, leaving the lip behind
    translate([0, 0, hatch_z])
        rotate([90, 0, 0])
            translate([0, 0, 0])
                linear_extrude(height = body_od / 2 - wall_thickness - hatch_lip + 1)
                    square([hatch_w - 2 * hatch_lip,
                            hatch_h - 2 * hatch_lip],
                           center = true);
}

module electronics_bay() {
    difference() {
        union() {
            translate([0, 0, coupler_overlap])
                body_section(bay_length);
            // Lower coupler (sticks down into the fin can)
            integrated_coupler(coupler_overlap + 1);
            // Upper coupler (sticks up into the parachute bay)
            translate([0, 0, coupler_overlap + bay_length - 1])
                integrated_coupler(coupler_overlap + 1);
            // Internal structure
            translate([0, 0, coupler_overlap])
                shelf();
            translate([0, 0, coupler_overlap])
                standoffs();
        }
        // Hatch
        translate([0, 0, coupler_overlap])
            hatch_pocket();
    }
}

// -------- snap-fit hatch cover --------
// Curved panel that matches body OD. Sits in the hatch pocket
// against the inner lip; press fit using hatch_clear.
cover_thickness = wall_thickness;       // flush with body OD

module hatch_cover() {
    cw = hatch_w - 2 * hatch_clear;
    ch = hatch_h - 2 * hatch_clear;

    difference() {
        // Curved shell matching body OD
        intersection() {
            difference() {
                cylinder(h = cw, d = body_od);
                translate([0, 0, -1])
                    cylinder(h = cw + 2, d = body_od - 2 * cover_thickness);
            }
            // Trim to hatch footprint (a chord on the cylinder)
            translate([body_od / 2 - cover_thickness - 0.1,
                       -ch / 2,
                       0])
                cube([cover_thickness + 1, ch, cw]);
        }
        // Finger-pull notch on the outer face
        translate([body_od / 2 + 0.5, 0, cw / 2])
            rotate([0, 90, 0])
                cylinder(h = 2, d = 6, center = true);
    }
}

// -------- render --------
if (render == "bay")        electronics_bay();
else if (render == "cover") hatch_cover();
