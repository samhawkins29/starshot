// =============================================================
// fins.scad - swept-back clipped delta fin (print 4)
// =============================================================
// Lays flat on the build plate. The root tab passes through the
// fin slot in the fin can and bonds to the motor mount tube
// (through-the-wall mounting). Add an epoxy fillet around the
// root after assembly for aerodynamics and strength.
// =============================================================

include <params.scad>;

// Fin sweep — leading edge offset from root LE to tip LE
sweep_offset = fin_span * tan(fin_sweep);

// Tab dimensions: depth reaches from outer body wall to MMT
tab_length   = fin_root_chord;
tab_depth    = fin_tab_depth;            // see params.scad

// Optional small chamfer on the leading and trailing edges to
// improve aerodynamics. Subtractive chamfer applied after extrusion.
edge_chamfer = 0.6;

module fin_profile() {
    polygon([
        [0,                              0],            // root LE
        [fin_root_chord,                 0],            // root TE
        [sweep_offset + fin_tip_chord,   fin_span],     // tip TE
        [sweep_offset,                   fin_span]      // tip LE
    ]);
}

module fin() {
    union() {
        // Main fin
        linear_extrude(height = fin_thickness)
            fin_profile();

        // Root tab — sticks below the root edge into the airframe
        translate([0, -tab_depth, 0])
            linear_extrude(height = fin_thickness)
                square([tab_length, tab_depth]);
    }
}

fin();
