// =============================================================
// params.scad - shared parameters for the Starshot model rocket
// =============================================================
// All dimensions in mm. Include in every other .scad file:
//     include <params.scad>;
// =============================================================

// Smoothness of curves (raise for final renders, lower for preview)
$fn = 100;

// -------------------------------------------------------------
// Airframe (3-inch high-power class)
// -------------------------------------------------------------
body_od        = 76;        // outer diameter of body tube
body_id        = 72;        // inner diameter of body tube
wall_thickness = 2;         // (body_od - body_id) / 2

// -------------------------------------------------------------
// Aerotech H128W motor
// -------------------------------------------------------------
motor_od       = 29;        // motor case OD
motor_length   = 124;       // motor case length

// -------------------------------------------------------------
// Motor mount tube (MMT) — holds the motor inside the fin can
// -------------------------------------------------------------
mmt_id         = 29.4;      // motor + slip-fit clearance
mmt_od         = 33.4;      // 2 mm wall around the motor
mmt_length     = 130;       // slightly longer than the motor

// -------------------------------------------------------------
// Standard fits / clearances
// -------------------------------------------------------------
tol            = 0.2;       // press fit (just snug)
slip           = 0.4;       // slip fit (slides easily)

// -------------------------------------------------------------
// Couplers — short tubes that join body sections
// -------------------------------------------------------------
coupler_od     = body_id - tol;   // 71.8 — slides into body ID
coupler_id     = coupler_od - 2 * wall_thickness;  // inner cavity
coupler_length = 40;
coupler_overlap = 30;       // length couplers protrude beyond body

// -------------------------------------------------------------
// M3 hardware (socket cap screws)
// -------------------------------------------------------------
m3_clearance   = 3.4;       // through-hole for an M3 bolt
m3_tap         = 2.6;       // self-tap into plastic (no insert)
m3_head_d      = 6.0;       // socket head OD
m3_head_h      = 3.2;       // socket head height

// -------------------------------------------------------------
// Fins (3-fin trim — drag reduction over the original 4-fin design)
// -------------------------------------------------------------
fin_root_chord = 100;
fin_tip_chord  = 30;
fin_span       = 70;
fin_sweep      = 30;        // sweep angle of leading edge, degrees
fin_thickness  = 3;
fin_count      = 3;

// Fin slot in body wall and fin tab dimensions
fin_slot_w     = fin_thickness + 2 * tol;          // matches tab + clearance
fin_tab_depth  = (body_od - mmt_od) / 2 + 1;       // through wall to MMT

// -------------------------------------------------------------
// General
// -------------------------------------------------------------
chamfer        = 0.5;       // small assembly chamfer
