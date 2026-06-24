# Starshot — Assembly Guide

A complete printable model rocket sized for the Aerotech H128W motor
(29 mm × 124 mm). All parts are designed for the Bambu Lab HD2
(256 × 256 × 256 mm build volume) printed in ASA.

> Final dimensions: 76 mm OD × ~750 mm long, 3 swept fins,
> through-the-wall mounting, 29 mm motor mount, Von Karman nose,
> boat tail.

---

## Parts list

| File                  | Qty | Notes                                                |
| --------------------- | --- | ---------------------------------------------------- |
| `params.scad`         |  -  | Shared parameters. Included by every other file.     |
| `nose_cone.scad`      |  1  | Von Karman (LD-Haack), hollow, eyelet near tip.      |
| `electronics_bay.scad`|  1  | Plus 1× hatch cover (re-render with `render="cover"`). |
| `parachute_bay.scad`  |  1  | Open tube with shear-pin holes and guide rails.      |
| `fin_can.scad`        |  2  | One half_a, one half_b. Bolted along the seam. Includes integrated boat tail. |
| `fins.scad`           |  3  | Lay flat on the bed.                                 |
| `motor_retainer.scad` |  1  | Friction-fit cap.                                    |
| `coupler.scad`        |  2  | One between parachute bay and e-bay; spare.          |
| `launch_lug.scad`     |  2  | One forward, one aft on the same side.               |

---

## Print settings (ASA)

ASA needs an enclosed chamber to avoid layer splitting and warp.
The HD2's heated chamber is ideal — keep the door closed and the
exhaust off until the end of the print.

| Setting             | Value                                            |
| ------------------- | ------------------------------------------------ |
| Nozzle temperature  | 250–260 °C                                       |
| Bed temperature     | 100–110 °C                                       |
| Chamber             | 45–55 °C (closed chamber, exhaust closed)        |
| First layer         | 0.24 mm, 25 mm/s                                 |
| Layer height        | 0.20 mm (0.16 mm for nose cone if you want it smoother) |
| Wall loops          | 4 (5 for fin can halves and fins)                |
| Top / bottom layers | 5 / 5                                            |
| Infill              | 25 % gyroid (40 % for fin can, 100 % for fins)   |
| Cooling             | OFF for first 3 layers; 20–30 % above that       |
| Supports            | None — every part is designed to print without supports in the recommended orientation |
| Brim                | 5 mm brim on the fin can halves and launch lugs  |

> **Tip:** dry the ASA spool for 4 h at 80 °C before printing. Wet
> ASA prints stringy and weak.

### Per-part orientation

| Part                  | Orientation                                                     |
| --------------------- | --------------------------------------------------------------- |
| Nose cone             | Tip up, shoulder on the bed.                                    |
| Electronics bay       | Vertical, on the lower coupler ring.                            |
| Parachute bay         | Vertical, on either end.                                        |
| Fin can (each half)   | Seam (flat) face down on the bed — the file already orients it. |
| Fins                  | Flat on the bed, root tab pointing toward you.                  |
| Motor retainer        | Open end up, closed face on the bed.                            |
| Couplers              | Vertical, on either end.                                        |
| Launch lugs           | Head down on the bed (curved base faces up).                    |
| Hatch cover           | Inside (concave) face down on the bed; brim recommended.        |

---

## Hardware needed

| Item                                 | Qty   | Used for                              |
| ------------------------------------ | ----- | ------------------------------------- |
| M3 × 8 mm socket cap screws          | ~24   | Coupler-to-body, fin can seam, hatch  |
| M3 × 6 mm socket cap screws          | 8     | ESP32 standoffs, retainer set screws  |
| #2-56 nylon shear pins (or 2.5 mm)   | 3     | Nose cone retention                   |
| 2.5 mm steel cable shock cord, 2 m   | 1     | Nose-to-fin can recovery harness      |
| Quick links / swivels                | 2     | Shock cord attachments                |
| 60 cm ripstop nylon parachute        | 1     | Recovery                              |
| 30 minute clear epoxy                | -     | Fin bonding, centering rings, lugs    |
| ASA filament                         | ~600 g| All printed parts                     |
| Aerotech H128W reload + 29 mm casing | 1     | Motor                                 |

---

## Assembly order

Work from the inside out: motor mount and fins first, then close
up the fin can, then the recovery train.

### 1. Fin can sub-assembly

1. Print both fin can halves (`part = "half_a"` and `"half_b"`),
   the 3 fins and the motor retainer.
2. Dry-fit the two halves around the integrated motor mount tube
   and the centering rings. The bolt flanges should meet flush.
   Sand any high spots until they close cleanly with no gap.
3. Slide the 3 fin root tabs through the slots (120° spacing) from
   the outside. The tab should bottom out against the motor mount tube.
4. With everything dry-clamped together, run a continuous bead of
   epoxy along **every** root-tab/MMT joint and along the
   centering ring–to–MMT seams. Wipe excess off the outer wall.
5. While still wet, bolt the two halves together with M3 × 8 socket
   screws through the seam flanges (4 bolts). Snug, do not over-
   tighten — ASA will crack.
6. Apply external epoxy fillets at the fin–body root, both sides
   of every fin. ~6 mm fillet radius. Let cure 24 h before flight.

### 2. Recovery / e-bay

1. Print the electronics bay, then re-render with `render = "cover"`
   and print the hatch cover.
2. Mount the ESP32 / flight computer to the four standoffs with
   M3 × 6 screws.
3. Route any wiring through the wire holes in the shelf into the
   coupler regions above and below.
4. Tie the shock cord to the eyelet boss on the inner side of the
   forward coupler (drill if needed) — or anchor with an epoxied
   U-bolt on the upper bulkhead.

### 3. Body assembly

Bottom to top:

```
fin_can (top opening)
  └── e-bay (lower coupler slides in, M3 bolts through body)
        └── e-bay body section (200 mm)
              └── e-bay (upper coupler slides into parachute bay)
                    └── parachute_bay (150 mm)
                          └── nose_cone shoulder + shear pins
```

1. Slide the e-bay's lower coupler into the open top of the fin can.
   Through-drill 4 M3 clearance holes around the joint and bolt
   with M3 × 8 socket screws.
2. Slide the parachute bay over the e-bay's upper coupler.
   Through-drill 4 M3 holes and bolt the same way.
3. Fold the parachute and load it into the parachute bay with the
   shock cord coiled on top.
4. Fit the nose cone shoulder into the parachute bay top. Drill
   2.5 mm holes through the body and shoulder at the 3 marked
   shear-pin positions and insert nylon shear pins.

### 4. Launch lugs

1. Mark a vertical line down one side of the rocket from below the
   nose cone to above the fins.
2. Position one launch lug ~50 mm below the nose cone shoulder
   and the second ~50 mm above the top fin slot.
3. Sand the curved base lightly and bond with epoxy. Hold with
   tape until cured. The two button heads must be perfectly
   aligned axially, or the rocket will bind on the rail.

### 5. Motor and retainer

1. Slide the H128W motor case into the motor mount tube from the
   aft end. It should bottom out against the upper centering ring.
2. The boat tail wraps the bottom of the MMT, so the original
   slip-on retainer cap won't fit. Retain the motor with a
   single M3 × 12 set screw through the MMT wall, threading just
   above the aft closure (drill a 2.6 mm tap hole 8 mm above the
   aft face). The screw bears on the motor case.
3. Re-check the screw after every flight — ASA threads soften
   slightly on heat-soak.

---

## Where the electronics go

```
        ┌─────────────┐  <- nose cone (eyelet for shock cord)
        │             │
        │             │
        ├─────────────┤  <- shear pins
        │  parachute  │
        │  + cord     │
        ├─────────────┤  <- coupler joint (M3 bolts)
        │             │
        │             │
        │ ┌─────────┐ │  <- ESP32 / flight computer on standoffs
        │ │ FLIGHT  │ │     (shelf at z = 70 inside e-bay)
        │ │ COMP.   │ │     Battery zip-tied below shelf.
        │ └─────────┘ │
        │  HATCH ───→ │  <- removable cover for charging / arming
        │             │
        ├─────────────┤  <- coupler joint (M3 bolts)
        │  ┌──┐       │
        │  │MMT│ fins │
        │  │  │       │
        │  │H128│     │
        │  └──┘       │
        ├─────────────┤  <- aft closure ring
        │  retainer   │  <- knurled cap, M3 set screws
        └─────────────┘
```

The shelf has two 8 mm wiring holes — one for power leads down to
the motor section (e.g. e-match for ejection charge), one for
sensor / antenna leads up into the parachute bay.

---

## Surface finishing

The simulator (`flight_sim.py --compare-drag`) puts the apogee
penalty for raw printed plastic at roughly 15 % vs. a properly
finished airframe — same motor, same mass. The layer lines on a
0.2 mm print read as "fully rough" at flight Reynolds numbers, so
the boundary layer trips early and skin friction roughly doubles
relative to a fair surface. A morning of sanding gets most of it
back.

Do this on the nose cone, fin can outer wall, fins, and the
parachute / e-bay body sections. Skip the inside of any tube —
it's hidden, never sees the airstream, and sanding inside curved
surfaces is miserable.

### 1. Sand to fair (220 → 400 → 600)

1. **220 grit, dry.** Knock down the layer lines and any blobs.
   Don't try to remove them — just take the peaks off until the
   surface looks uniformly matte. Stop once you can't feel the
   ridges with a fingernail.
2. **400 grit, wet.** A drop of dish soap in the sanding water
   keeps the paper from clogging. The goal is to remove the 220
   scratches, not to flatten further. ASA loads the paper fast,
   so rinse the sheet every minute or so.
3. **Set aside, don't go to 600 yet.** Filler primer needs a
   400-grit tooth to bite, so 600 here would be wasted work.

### 2. Filler primer

Use a sandable filler primer. Rustoleum "Filler Primer" (grey,
spray) or Duplicolor "Sandable Primer" both work; anything
labelled "high-build" or "filler" is fine. Avoid plain
spray-paint primers — they don't fill layer lines.

1. Two light coats, ~10 minutes apart. Hold the can ~25 cm away;
   the goal is wet but not running.
2. Cure 1 h in still air at room temperature, then ~30 min more
   in the sun if available (UV speeds the cure).
3. **400 grit, wet, until the layer lines vanish.** This is the
   step that actually removes the print texture. You should see
   the primer thinning over the high spots and pooling in the
   layer-line valleys; sand until the colour is uniform with no
   "stripes". Re-prime any spots you sand through to bare ASA.

### 3. Final pass (600 grit) and optional clear coat

1. **600 grit, wet.** A quick once-over — you're polishing the
   primer, not removing it. Surface should feel like glass.
2. Wipe with a tack cloth or isopropyl alcohol; let it flash off
   before any clear coat.
3. **Optional: 2K clear or rattle-can clear coat.** ASA is
   already UV-stable, so this is purely for smoothness — a clear
   coat fills the 600-grit micro-scratches and adds 1–2 % to the
   polish factor. Skip it if you're flying in dusty conditions
   (the clear collects scratches and looks worse than bare
   primer after a few flights).

### Where to be careful

* **Fin leading edges.** Round to ~0.5 mm radius before the 220
  pass. A square LE will hold a vortex on one side and the fin
  buffets at apogee.
* **Boat tail / body junction.** Don't sand a fillet here — the
  taper should remain a sharp line at the joint. A fillet
  defeats the boat tail.
* **Nose cone tip.** The tip is solid in the print but thin.
  Sand lightly and check axial alignment after — a tip that's
  off-axis by even 1 mm reads as a permanent angle of attack.
* **Shear-pin holes** must be re-drilled clean after primer.
  Primer plugs them and they won't shear cleanly at deployment.

---

## Pre-flight checklist

- [ ] Fin fillets fully cured, no cracks.
- [ ] Motor retainer set screws tightened.
- [ ] Nose cone shear pins installed (3).
- [ ] Parachute folded and packed; shock cord routed clear of vent.
- [ ] Flight computer armed; battery voltage logged.
- [ ] Launch lugs aligned and free of paint/epoxy bumps.
- [ ] Rail clean and lubricated.
- [ ] Sky clear, recovery area clear, range officer notified.

Fly safe.
