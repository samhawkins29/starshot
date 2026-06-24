// =============================================================
// nose_cone.scad - Von Karman (LD-Haack, C=0) nose cone
// =============================================================
// Print orientation: tip up, shoulder on the bed, no supports.
// One piece. Hollow with 2 mm walls. Eyelet near the tip for
// shock cord attachment.
//
// Profile: r(x) = (R / sqrt(pi)) * sqrt(theta - sin(2*theta)/2)
//          theta = acos(1 - 2*x/L), x measured from the tip.
// LD-Haack minimises wave drag for a fixed length and base
// diameter -- ~5% lower transonic Cd than a tangent ogive of
// equal fineness.
// =============================================================

include <params.scad>;

// -------- nose cone geometry --------
nose_length      = 180;             // VK length (base to tip)
nose_base_r      = body_od / 2;     // 38 mm — matches body OD
nose_wall        = 2;               // shell thickness
shoulder_length  = 30;
shoulder_od      = body_id - tol;   // 71.8 — slip fit into body tube
step_height      = 1;               // small step between shoulder and OD

// Eyelet: a horizontal hole through the upper part of the cone
eyelet_d         = 4;               // shock-cord hole
eyelet_z_below   = 25;              // distance from tip down to hole

vk_segments      = 96;              // resolution along the curve

// Von Karman radius as a function of axial position z, where z=0
// is at the base and z=L is at the tip. Substituting x = L - z
// into the canonical (tip-origin) formula gives:
//     theta = acos(2*z/L - 1)
// OpenSCAD's trig is in degrees; the (theta - sin(2*theta)/2)
// term needs theta in radians, while sin(2*theta) takes degrees,
// so we keep both forms.
function vk_radius(z, L, R) =
    let(t_deg = acos(2 * z / L - 1),
        t_rad = t_deg * PI / 180)
    (R / sqrt(PI)) * sqrt(t_rad - sin(2 * t_deg) / 2);

module vk_solid(L, R) {
    // 2D profile swept around the axis. Start at the base axis,
    // walk up the curve to the tip, the polygon closes back down
    // the axis automatically.
    pts = concat(
        [[0, 0]],
        [for (i = [0 : vk_segments])
            let(z = i * L / vk_segments)
            [vk_radius(z, L, R), z]]
    );
    rotate_extrude(angle = 360)
        polygon(pts);
}

module nose_cone() {
    difference() {
        union() {
            // Shoulder that slides into the body tube
            cylinder(h = shoulder_length, d = shoulder_od);
            // Stop step — sits flush with body tube top
            translate([0, 0, shoulder_length])
                cylinder(h = step_height,
                         d1 = shoulder_od,
                         d2 = body_od);
            // VK body
            translate([0, 0, shoulder_length + step_height])
                vk_solid(nose_length, nose_base_r);
        }

        // Hollow shoulder cavity
        translate([0, 0, -1])
            cylinder(h = shoulder_length + 2,
                     d = shoulder_od - 2 * nose_wall);

        // Hollow VK — same profile scaled inward by nose_wall in
        // every direction so the shell thickness is uniform-ish.
        // The vertical scale leaves a solid cap at the tip.
        translate([0, 0, shoulder_length + step_height])
            scale([(nose_base_r - nose_wall) / nose_base_r,
                   (nose_base_r - nose_wall) / nose_base_r,
                   (nose_length - nose_wall) / nose_length])
                vk_solid(nose_length, nose_base_r);

        // Eyelet hole near the tip for the shock cord
        translate([0, 0,
                   shoulder_length + step_height + nose_length - eyelet_z_below])
            rotate([90, 0, 0])
                cylinder(h = body_od + 10, d = eyelet_d, center = true);
    }
}

nose_cone();
