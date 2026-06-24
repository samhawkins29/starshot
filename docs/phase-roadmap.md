# Starshot phase roadmap

A staged plan that gets us from "first powered hop" to "3 km on an
I-class motor" without skipping the engineering homework. Each phase has a
**goal**, **success criteria**, and **gate** -- the gate is the test that has
to pass before moving on.

---

## Phase 0 -- Bench shakedown

**Goal:** validate every subsystem on the bench, with no motor in the building.

| Task | Status |
| --- | --- |
| Flash firmware, observe boot self-test | -- |
| BMP388 reads sane pressure (~1013 hPa indoors) | -- |
| LSM6DSO32 reads ~9.81 m/s² on the +Z axis when rocket is upright | -- |
| GPS gets 3D fix outdoors within 90 s | -- |
| LoRa link test: walk 200 m line-of-sight, all packets received | -- |
| SD card creates `flightNNN.csv` and logs at 50 Hz under simulated flight | -- |
| Servo-actuated drogue door opens on a faked APOGEE state | -- |
| Servo-actuated main door opens on a faked altitude crossing | -- |
| Pyro continuity dashboard accurately reflects ematch presence | -- |
| Arm switch transitions PAD ⇄ ARMED on dashboard | -- |
| Uplink ABORT command fires both deploys (ground bench-only test) | -- |

**Gate:** record a full bench "flight" by tilting the av-bay through a faked
trajectory; verify the dashboard, SD CSV, and apogee detector all agree.

---

## Phase 1 -- First flight (target apogee 1 km AGL)

**Motor:** Aerotech H128W-14A (29 mm, 176 Ns) or H180W-10A.
**Airframe:** 54 mm body tube, 3D-printed nose cone (PETG, infill ≥ 40%),
fiberglass fins, removable av-bay.

### Mechanical milestones

1. Print + post-process airframe parts.
2. Static load test fins to 30 N each (ten times rocket weight).
3. Av-bay vibration test: shake on a paint-can shaker for 60 s, verify no
   electronics shake loose, no SD-card dropouts in the log.
4. Recovery harness pull test: 50 kg static load on shock cord knots.
5. Ground ejection test: 0.5 g black powder, verify chute deploys and
   parachute lines don't tangle.

### Flight expectations

* Apogee: ~ 800-1000 m AGL (depends on Cd & dry mass; run sim per build).
* Max velocity: ~ 110 m/s (Mach 0.32).
* Max acceleration: ~ 14 g.
* Total flight time: 90-120 s from launch to landing under main.

### Success criteria

- [ ] Clean liftoff, vertical attitude through boost.
- [ ] Apogee detected within 0.5 s of true apogee (verify post-flight).
- [ ] Drogue deploys, main deploys at 300 m AGL.
- [ ] Landing under main at < 5 m/s.
- [ ] Telemetry received continuously; max packet loss in any 10 s window
      under 30%.
- [ ] SD log file complete from boot through landing.
- [ ] Rocket walks home (or is at most ~500 m from pad).

### Gate to Phase 2

Two consecutive successful Phase 1 flights, with no recovery anomalies and
all data products complete.

---

## Phase 2 -- Higher and faster (target apogee 3 km AGL)

**Motor:** Aerotech I200W-14A (38 mm, 380 Ns).
**Airframe upgrade:** 38 mm motor mount, longer body, dual-deploy avionics
bay with separate drogue and main charges.

### New mechanical work

1. Bigger fin can (38 mm motor, fins relocated rearward).
2. Increased fillet radius for transonic flight.
3. New nose cone profile (Von Kármán) printed in nylon, infill ≥ 50%.
4. Heavier shock cord (8 mm tubular nylon).
5. Larger main chute (90 cm dia.) to keep landing speed below 5 m/s with
   added mass.

### New software work

* Add transonic Mach correction to the barometer altitude (above ~ Mach 0.5
  the static port reading is biased; correct using a polynomial in M).
* Tweak Kalman R values for the higher-speed regime; rerun simulation to
  re-tune apogee detector hysteresis.
* Optional: dual-deploy via separate ematch wells with independent
  continuity sense (already in the firmware -- just need the hardware).

### Success criteria

- [ ] Stable boost through transonic.
- [ ] Apogee detection works above 2 km despite faster vertical velocity
      and thinner air.
- [ ] Telemetry link survives at apogee (range ~3 km slant) -- consider
      dropping to SF10 if margin is tight.
- [ ] Recovery sequence as Phase 1.

### Gate to Phase 3

One Phase 2 success and a written failure mode review of *what could have
gone wrong* but didn't.

---

## Phase 3 -- Stretch goals (no commitment)

* Active roll control via reaction-wheel or canard.
* Custom PCB to replace the breadboarded flight computer.
* Onboard camera (RunCam Atom or similar) timed to apogee.
* Dual-frequency GPS for sub-meter recovery accuracy.
* L1 (NAR/TRA) high-power certification flight.

---

## Open engineering questions

| # | Question | Owner | Notes |
| --- | --- | --- | --- |
| 1 | Cd of the Phase-1 airframe -- measure or assume 0.55? | -- | Wind-tunnel cardboard test could tighten this. |
| 2 | Battery brownout under boost vibration | -- | Add a 1000 µF cap across the 5 V rail. |
| 3 | LoRa antenna placement -- internal coil or external whip? | -- | Internal is mechanically simpler but loses ~ 4 dB. |
| 4 | Should the ground station log RAW packets *and* parsed CSV? | -- | Useful for replaying a corrupted feed. |
