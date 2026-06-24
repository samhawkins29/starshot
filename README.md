# Starshot

A 3D-printed model rocket with a custom ESP32-based flight computer, GPS
tracking, real-time LoRa telemetry, and a desktop ground station.

> Originally **Project Atlas**. Renamed to **Starshot** because every
> hobbyist's rocket is named Atlas. There's only one Starshot.

```
   ^                              .
  /|\                            /|\
   |     PHASE 1: 1 km AGL on H-class motor.   *
   |     PHASE 2: 3 km AGL on I-class motor.
   |
   |
  ===
```

## What's in this repo

| Folder | What |
| --- | --- |
| `firmware/flight_computer/` | ESP32-S3 flight computer firmware (Arduino / PlatformIO) |
| `ground_station/` | Python tkinter ground station GUI + serial reader + replay tool |
| `simulation/` | Python 1D flight simulator with Aerotech motor data |
| `docs/` | Phase roadmap and flight log template |
| `3d_models/` | (placeholder) CAD/STL files for nose cone, fins, body, av-bay |

## Hardware bill of materials (Phase 1)

| Subsystem | Part | Notes |
| --- | --- | --- |
| MCU | Adafruit Feather ESP32-S3 (8 MB flash) | dual-core, USB-C |
| IMU | LSM6DSO32 (Adafruit #4692) | ±32 g accel, 2000 dps gyro |
| Barometer | BMP388 (Adafruit #3966) | ~10 cm altitude resolution |
| GPS | u-blox NEO-M9N | 25 Hz update rate, 4 GNSS |
| Radio | RFM95W LoRa, 915 MHz | ~5-10 km LOS at SF9 |
| Storage | microSD card breakout | 32 GB SDHC |
| Recovery | 2× MG90S servos + 2× ematches | redundant deployment |
| Power | 1S 18650 Li-ion + boost to 5 V | ~2 hour pad time |
| Buzzer + LEDs | piezo + onboard NeoPixel + ARMED LED | audible/visual status |
| Switches | screw-key arming switch | safety interlock |

Ground station receiver: a second ESP32 with an RFM95W, running a tiny sketch
that forwards every received LoRa packet over USB serial.

## Building the firmware

### PlatformIO (recommended)
```
cd firmware/flight_computer
pio run -t upload
pio device monitor
```

### Arduino IDE
1. Install the **arduino-esp32** core (Boards Manager).
2. Install libraries via the Library Manager:
   - Adafruit LSM6DS
   - Adafruit BMP3XX Library
   - Adafruit Unified Sensor
   - LoRa (sandeepmistry)
   - ESP32Servo (madhephaestus)
3. Open `firmware/flight_computer/flight_computer.ino` and upload.

## Running the ground station

```
cd ground_station
pip install -r requirements.txt
python ground_station.py --port COM5 --baud 115200
```

If your receiver firmware uses the FRAMED transport (sentinel + length + RSSI),
add `--framed`.

## Running the simulator

```
cd simulation
pip install -r requirements.txt
python flight_sim.py --motor H128W-14A
python flight_sim.py --compare H128W-14A H180W-10A I200W-14A
```

## Replaying a logged flight

```
cd ground_station
python flight_replay.py path/to/flight001.csv
python flight_replay.py --animate path/to/flight001.csv
python flight_replay.py --ground logs/ground_log_20260428_120000.csv
```

## Pre-flight checklist

Before every launch -- yes, every one.

### T-30 minutes (workshop)
- [ ] Battery voltage > 3.9 V
- [ ] microSD card inserted, free space verified
- [ ] Recovery: drogue and main folded and packed
- [ ] Ematches inserted, leads visible, **continuity confirmed via dashboard**
- [ ] Servos move freely (test with arm switch off)
- [ ] Body screws torqued; av-bay sealed
- [ ] GPS sees sky and gets fix at the workshop door (cold-start can take 1-2 minutes)

### T-5 minutes (pad)
- [ ] Rocket on rail, vertical
- [ ] Arm switch in **DISARM** position
- [ ] Ground station receives telemetry (state = PAD)
- [ ] Battery voltage on dashboard > 3.8 V
- [ ] Pyro continuity: both DROGUE and MAIN green
- [ ] SD logging confirmed via the SD chip on the dashboard
- [ ] GPS fix obtained, lat/lon match expected pad coordinates
- [ ] Wind below personal limit (typical: 6 m/s sustained)
- [ ] Launch site cleared (no people downrange of expected drift)

### T-30 seconds
- [ ] Arm switch -> **ARMED**, dashboard state -> ARMED, beep heard
- [ ] Final RF signal strength check
- [ ] "Launching now" announcement on the range

### Post-flight
- [ ] Walk to recovered rocket, *do not* press anything until disarmed
- [ ] Disarm switch -> **DISARM**
- [ ] Disconnect battery before opening av-bay
- [ ] SD card -> back up the .csv file *before* powering up again
- [ ] Fill out `docs/flight-log.md`

## Flight state machine

```
   ┌────────┐  arm switch       ┌────────┐  accel > 3 g   ┌────────┐
   │  PAD   ├──────────────────▶│ ARMED  ├───────────────▶│ BOOST  │
   └────────┘                   └────────┘                └────┬───┘
                                                               │ accel < 0
                                                               ▼
        ┌──────────┐  altitude < 300 m AGL    ┌──────────┐  v < 0
        │  MAIN    │◀───────────────────────┤ DROGUE   │◀────────────┐
        │ DESCENT  │                          │ DESCENT  │             │
        └────┬─────┘                          └──────────┘     ┌───────┴──┐
             │ |v| < 2 m/s for 5 s                              │ APOGEE   │
             ▼                                                  └────▲─────┘
        ┌────────┐                                                   │
        │ LANDED │                                                   │
        └────────┘                                                   │
                                          ┌────────┐                 │
                                          │ COAST  ├─────────────────┘
                                          └────────┘
```

## Design priorities, in order

1. **Don't hurt anyone.** Redundant deployment, key-switch arming, audible
   state changes, abort uplink. The rocket should fail safe, not silent.
2. **Recover the data.** Fly with SD logging *and* live telemetry; either
   alone is one bad day from a full loss.
3. **Make tuning easy.** All thresholds live in `firmware/flight_computer/config.h`.
   Pre-flight tweaks should never need a multi-file refactor.
4. **Keep it cheap.** All listed components are < $250 total.

## Project status

See [`docs/phase-roadmap.md`](docs/phase-roadmap.md). Phase 1 firmware and
ground software are complete and ready for bench testing; airframe and av-bay
mechanical design are next.

## License

Personal project, no license claim. Don't blame me if your rocket eats your
roof.
