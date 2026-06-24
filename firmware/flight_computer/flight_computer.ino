// =============================================================================
// Starshot Flight Computer -- main sketch
// =============================================================================
// Target: ESP32-S3 (Adafruit Feather ESP32-S3 or equivalent).
// Toolchain: Arduino IDE 2.x with the espressif/arduino-esp32 core, OR
//            PlatformIO using framework=arduino, platform=espressif32.
//
// Required libraries (Arduino Library Manager):
//   - Adafruit LSM6DSO32
//   - Adafruit BMP3XX Library
//   - Adafruit Unified Sensor
//   - LoRa (sandeepmistry)
//   - ESP32Servo (madhephaestus)
//   - SD (built-in)
//
// =============================================================================
//                              Top-level loop
// -----------------------------------------------------------------------------
// 1. Sample sensors (IMU, baro, GPS).
// 2. Run Kalman filter -> altitude / velocity / accel estimates.
// 3. Run apogee detector.
// 4. Tick the state machine; act on transitions (deploy, log event, etc.).
// 5. Periodically transmit telemetry (rate depends on flight state).
// 6. Periodically log to SD (rate depends on flight state).
// 7. Service uplink commands.
//
// Loop rate target: ~200 Hz (5 ms cycle).
// =============================================================================

#include <Arduino.h>
#include "config.h"
#include "sensors.h"
#include "filters.h"
#include "state_machine.h"
#include "telemetry.h"
#include "deployment.h"
#include "data_logger.h"

// -----------------------------------------------------------------------------
// Globals
// -----------------------------------------------------------------------------
Sensors         g_sensors;
Telemetry       g_telem;
Deployment      g_deploy;
DataLogger      g_logger;
StateMachine    g_state;

AltitudeKalman  g_kalman;
ApogeeDetector  g_apogee;

// Latest sensor samples
ImuSample   g_imu;
BaroSample  g_baro;
GpsSample   g_gps;

// On-pad calibration biases.
float g_az_bias_ms2 = G0;     // assumes rocket sits +Z up
uint32_t g_last_telem_ms = 0;
uint32_t g_last_log_ms   = 0;
uint32_t g_last_arm_check_ms = 0;
uint32_t g_last_kf_ms = 0;

// Status LEDs
inline void setStatusLed(bool on)  { digitalWrite(PIN_LED_STATUS, on ? HIGH : LOW); }
inline void setArmedLed(bool on)   { digitalWrite(PIN_LED_ARMED,  on ? HIGH : LOW); }
inline bool readArmSwitch()        { return digitalRead(PIN_ARM_SWITCH) == LOW; }

// -----------------------------------------------------------------------------
// Battery measurement
// -----------------------------------------------------------------------------
float readBatteryVoltage() {
    int raw = analogRead(PIN_BATT_SENSE);
    float v = ((float)raw / BATT_ADC_RESOLUTION) * BATT_ADC_VREF * BATT_DIVIDER_RATIO;
    return v;
}

// -----------------------------------------------------------------------------
// Buzzer helpers
// -----------------------------------------------------------------------------
void beep(uint32_t freq, uint32_t ms) {
    tone(PIN_BUZZER, freq, ms);
}

// Audible state announcements -- a unique tone per transition.
void announceState(FlightState s) {
    switch (s) {
        case STATE_PAD:            beep(880,  100); break;
        case STATE_ARMED:          beep(1320, 200); break;
        case STATE_BOOST:          beep(1760, 50);  break;
        case STATE_COAST:          beep(1480, 50);  break;
        case STATE_APOGEE:         beep(2000, 100); break;
        case STATE_DROGUE_DESCENT: beep(1000, 150); break;
        case STATE_MAIN_DESCENT:   beep(800,  150); break;
        case STATE_LANDED:         beep(500,  500); break;
        case STATE_ABORT:          beep(2500, 500); break;
        default: break;
    }
}

// -----------------------------------------------------------------------------
// Telemetry packet construction
// -----------------------------------------------------------------------------
void sendTelemetryNow() {
    TelemetrySnapshot t;
    t.t_ms             = millis();
    t.state            = g_state.state();
    t.latitude_deg     = g_gps.latitude_deg;
    t.longitude_deg    = g_gps.longitude_deg;
    t.altitude_baro_m  = g_kalman.altitude();
    t.altitude_gps_m   = g_gps.altitude_m;
    t.velocity_ms      = g_kalman.velocity();
    t.acceleration_ms2 = g_kalman.acceleration();
    t.temperature_c    = g_baro.temp_c;
    t.battery_v        = readBatteryVoltage();
    t.gps_fix          = g_gps.fix;
    t.armed            = (g_state.state() != STATE_PAD &&
                          g_state.state() != STATE_BOOT);
    t.drogue_deployed  = g_deploy.drogueDeployed();
    t.main_deployed    = g_deploy.mainDeployed();
    t.pyro_cont_drogue = g_deploy.drogueContinuity();
    t.pyro_cont_main   = g_deploy.mainContinuity();
    t.sd_ok            = g_logger.ok();

    uint8_t pkt[TELEM_PACKET_SIZE];
    size_t n = g_telem.buildPacket(t, pkt);
    g_telem.send(pkt, n);
}

// -----------------------------------------------------------------------------
// Pick the right rate for the current state
// -----------------------------------------------------------------------------
uint32_t telemPeriodMs(FlightState s) {
    if (s == STATE_LANDED) return (uint32_t)(1000.0f / TELEM_RATE_LANDED_HZ);
    if (s == STATE_PAD || s == STATE_ARMED)
        return (uint32_t)(1000.0f / TELEM_RATE_PAD_HZ);
    return (uint32_t)(1000.0f / TELEM_RATE_FLIGHT_HZ);
}

uint32_t logPeriodMs(FlightState s) {
    if (s == STATE_LANDED) return 1000 / LOG_RATE_LANDED_HZ;
    if (s == STATE_PAD || s == STATE_ARMED)
        return 1000 / LOG_RATE_PAD_HZ;
    return 1000 / LOG_RATE_FLIGHT_HZ;
}

// -----------------------------------------------------------------------------
// State transition handler -- runs deployment etc. on entry
// -----------------------------------------------------------------------------
void onStateEntry(FlightState s) {
    announceState(s);
    g_logger.event(millis(), flightStateName(s));

    switch (s) {
        case STATE_APOGEE:
            g_deploy.deployDrogue();
            g_logger.event(millis(), "DEPLOY_DROGUE");
            break;
        case STATE_MAIN_DESCENT:
            g_deploy.deployMain();
            g_logger.event(millis(), "DEPLOY_MAIN");
            break;
        case STATE_LANDED:
            g_deploy.safe();
            g_logger.flush();
            break;
        case STATE_ABORT:
            // Emergency: deploy everything, then safe.
            g_deploy.deployDrogue();
            g_deploy.deployMain();
            g_deploy.safe();
            g_logger.event(millis(), "ABORT");
            g_logger.flush();
            break;
        default:
            break;
    }
}

// -----------------------------------------------------------------------------
// Uplink command handler
// -----------------------------------------------------------------------------
void handleUplink() {
    uint8_t cmd;
    if (!g_telem.poll(cmd)) return;
    switch (cmd) {
        case CMD_DISARM:
            if (g_state.state() == STATE_ARMED) {
                g_state.forceState(STATE_PAD, millis());
                g_logger.event(millis(), "UPLINK_DISARM");
            }
            break;
        case CMD_ABORT:
            g_state.forceState(STATE_ABORT, millis());
            onStateEntry(STATE_ABORT);
            g_logger.event(millis(), "UPLINK_ABORT");
            break;
        case CMD_DEPLOY_NOW:
            g_deploy.deployDrogue();
            g_deploy.deployMain();
            g_logger.event(millis(), "UPLINK_DEPLOY_NOW");
            break;
        case CMD_PING:
            g_logger.event(millis(), "UPLINK_PING");
            // Reply with one extra packet so the ground station gets a quick ack.
            sendTelemetryNow();
            break;
        default: break;
    }
}

// -----------------------------------------------------------------------------
// Setup
// -----------------------------------------------------------------------------
void setup() {
    pinMode(PIN_LED_STATUS, OUTPUT);
    pinMode(PIN_LED_ARMED,  OUTPUT);
    pinMode(PIN_BUZZER,     OUTPUT);
    pinMode(PIN_ARM_SWITCH, INPUT_PULLUP);
    pinMode(PIN_BATT_SENSE, INPUT);

    Serial.begin(DEBUG_SERIAL_BAUD);
    delay(200);   // give USB-CDC a moment to enumerate

    Serial.printf("\n[STARSHOT] firmware v%d.%d.%d hw rev %s\n",
                  STARSHOT_FW_VERSION_MAJOR, STARSHOT_FW_VERSION_MINOR,
                  STARSHOT_FW_VERSION_PATCH, STARSHOT_HW_REV);

    // Boot beep -- C major arpeggio
    beep(523, 80); delay(100);
    beep(659, 80); delay(100);
    beep(784, 80); delay(150);

    setStatusLed(true);

    // Sensors
    if (!g_sensors.begin()) {
        Serial.println("[ERR] sensor init failed");
        // Three short low beeps mean BAD; we still continue so we can at least
        // log via GPS / radio.
        for (int i = 0; i < 3; ++i) { beep(300, 80); delay(120); }
    } else {
        Serial.println("[OK]  sensors online");
    }

    // SD logger
    if (!g_logger.begin()) {
        Serial.println("[WARN] SD card init failed -- continuing without log");
        beep(300, 200);
    } else {
        Serial.printf("[OK]  logging to %s\n", g_logger.filename());
    }

    // Telemetry
    if (!g_telem.begin()) {
        Serial.println("[WARN] LoRa init failed -- no telemetry");
        beep(300, 400);
    } else {
        Serial.println("[OK]  LoRa online");
    }

    // Deployment hardware
    g_deploy.begin();
    Serial.printf("[OK]  pyro continuity: drogue=%d main=%d\n",
                  g_deploy.drogueContinuity(), g_deploy.mainContinuity());

    // Ground reference: average barometer for 5 s on the pad.
    Serial.println("[..]  calibrating ground altitude...");
    if (g_sensors.calibrateGround(5000)) {
        Serial.printf("[OK]  ground altitude = %.2f m MSL\n",
                      g_sensors.groundAltitude());
    }
    g_kalman.reset(0.0f);

    g_state.begin();
    onStateEntry(STATE_PAD);

    g_last_kf_ms = millis();
    Serial.println("[OK]  ready -- on pad");
}

// -----------------------------------------------------------------------------
// Main loop
// -----------------------------------------------------------------------------
void loop() {
    uint32_t now = millis();

    // 1. Pump UART for GPS as often as possible.
    g_sensors.pumpGps();

    // 2. Read sensors.
    bool got_imu  = g_sensors.readImu(g_imu);
    bool got_baro = g_sensors.readBaro(g_baro);
    g_sensors.readGps(g_gps);

    // 3. Kalman filter step.
    float dt = (now - g_last_kf_ms) / 1000.0f;
    if (dt > 0.0001f) {
        g_kalman.predict(dt);
        g_last_kf_ms = now;
    }

    if (got_baro) {
        float agl = g_baro.altitude_m - g_sensors.groundAltitude();
        g_kalman.updateBaro(agl);
    }
    if (got_imu) {
        // Approximate vertical accel: take body-frame +Z, subtract bias.
        // For a fin-stabilized rocket axial deviation from vertical is small
        // through boost & coast, where we care most about accel.
        float az_inertial = g_imu.az - g_az_bias_ms2;
        g_kalman.updateAccel(az_inertial);
    }

    // 4. Apogee detector (only meaningful in COAST).
    if (g_state.state() == STATE_COAST) {
        if (g_apogee.update(g_kalman.velocity(),
                            g_kalman.altitude(),
                            now)) {
            g_state.forceState(STATE_APOGEE, now);
            onStateEntry(STATE_APOGEE);
        }
    }

    // 5. State machine update.
    StateInputs si;
    si.t_ms             = now;
    si.altitude_agl_m   = g_kalman.altitude();
    si.velocity_ms      = g_kalman.velocity();
    si.accel_g          = (got_imu ? (g_imu.az / G0) : 1.0f);
    si.arm_switch       = readArmSwitch();
    si.gps_fix          = g_gps.fix;

    FlightState transitioned = g_state.update(si);
    if (transitioned != STATE_COUNT) {
        onStateEntry(transitioned);
    }

    // Visual feedback: armed LED on whenever past PAD; status LED blinks 1Hz.
    setArmedLed(g_state.state() != STATE_PAD && g_state.state() != STATE_BOOT);
    setStatusLed(((now / 500) & 1) != 0);

    // 6. Periodic telemetry.
    if ((now - g_last_telem_ms) >= telemPeriodMs(g_state.state())) {
        g_last_telem_ms = now;
        sendTelemetryNow();
    }

    // 7. Periodic SD logging.
    if ((now - g_last_log_ms) >= logPeriodMs(g_state.state())) {
        g_last_log_ms = now;
        g_logger.log(now, g_state.state(),
                     got_imu  ? &g_imu  : nullptr,
                     got_baro ? &g_baro : nullptr,
                     g_gps.fix ? &g_gps : nullptr,
                     g_kalman.altitude(),
                     g_kalman.velocity(),
                     readBatteryVoltage());
    }

    // 8. Uplink commands.
    handleUplink();

    // 9. On-pad continuity / battery sanity (every 5 s).
    if ((now - g_last_arm_check_ms) >= 5000) {
        g_last_arm_check_ms = now;
        if (g_state.state() == STATE_PAD || g_state.state() == STATE_ARMED) {
            float v = readBatteryVoltage();
            if (v < 3.4f) {
                // Short low beep to nag the user
                beep(400, 50);
            }
        }
    }
}
