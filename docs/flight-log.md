# Flight Log

Fill out one of these for every powered launch. Keep the SD card data and
ground-station CSV alongside this file under `docs/flights/flight-NNN/`.

---

## Flight NNN

| Field | Value |
| --- | --- |
| Flight number | NNN |
| Date / time (local) | YYYY-MM-DD HH:MM |
| Site | (e.g., Black Rock Desert, NV; or your local club field) |
| Latitude / Longitude | |
| Site MSL altitude | m |
| Weather | (temp, sky, precip) |
| Wind at pad | m/s, direction |
| Wind aloft estimate | m/s, direction (if available) |
| Airframe revision | (rev / git hash) |
| Av-bay revision | |
| Firmware version | (matches `STARSHOT_FW_VERSION_*` in config.h) |
| Motor | (e.g., H128W-14A) |
| Dry mass (no motor) | g |
| All-up mass | g |
| Battery voltage at arming | V |
| Predicted apogee (sim) | m AGL |
| Predicted max velocity | m/s |
| Predicted max accel | g |

### Pre-flight

| Check | Pass / Fail | Notes |
| --- | --- | --- |
| Pyro continuity (drogue) | | |
| Pyro continuity (main) | | |
| Servo lock (drogue) | | |
| Servo lock (main) | | |
| GPS fix obtained | | |
| LoRa link confirmed | | |
| SD card verified | | |

### Flight events (from telemetry / SD log)

| Event | T+ (s) | Altitude AGL (m) | Velocity (m/s) | Notes |
| --- | --- | --- | --- | --- |
| LIFTOFF | 0.00 | 0 | 0 | |
| RAIL EXIT | | | | |
| BURNOUT | | | | |
| APOGEE | | | | |
| DROGUE DEPLOY | | | | |
| MAIN DEPLOY | | | | |
| LANDING | | | | |

### Measured vs predicted

| Metric | Predicted | Measured | Delta |
| --- | --- | --- | --- |
| Apogee (m AGL) | | | |
| Max velocity (m/s) | | | |
| Max acceleration (g) | | | |
| Time to apogee (s) | | | |
| Drogue descent rate (m/s) | | | |
| Main descent rate (m/s) | | | |
| Total flight time (s) | | | |

### Recovery

| Field | Value |
| --- | --- |
| Recovery distance from pad | m |
| Bearing to landing | deg |
| Damage report | |
| Reusable? | yes / no |

### Anomalies

(Anything weird in the data, hardware, or recovery. One bullet per anomaly.
If a state transition was late, say so. If telemetry dropped during boost,
say so.)

* (none / ...)

### Lessons learned

(What you'd do differently next time. Be specific. Vague TODO items belong in
the phase roadmap instead.)

* ...

### Attachments

- [ ] `flightNNN.csv` from SD card
- [ ] `ground_log_*.csv` from ground station
- [ ] Onboard photo / video (if equipped)
- [ ] Plot from `python flight_replay.py flightNNN.csv --save flightNNN.png`
