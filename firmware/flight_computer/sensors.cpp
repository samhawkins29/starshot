// =============================================================================
// Starshot - Sensor implementation
// =============================================================================
// Talks to:
//   - LSM6DSO32 6-axis IMU on I2C (Adafruit_LSM6DSO32 library)
//   - BMP388 barometer on I2C (Adafruit_BMP3XX library)
//   - u-blox NEO-M9N GPS via UART (NMEA 0183)
//
// The NMEA parser is hand-rolled for two reasons: it avoids pulling in
// TinyGPS++ (saves flash) and lets us extract the millisecond timestamp the
// instant a sentence completes, which matters for sensor fusion.
// =============================================================================

#include "sensors.h"
#include "config.h"

#include <Wire.h>
#include <Adafruit_LSM6DSO32.h>
#include <Adafruit_BMP3XX.h>
#include <math.h>
#include <string.h>
#include <stdlib.h>

namespace {
    Adafruit_LSM6DSO32 g_imu;
    Adafruit_BMP3XX    g_baro;

    // Convert NMEA ddmm.mmmm to decimal degrees.
    double nmeaToDecimal(const char *s, char hemi) {
        if (!s || !*s) return 0.0;
        double raw = atof(s);
        double deg = floor(raw / 100.0);
        double min = raw - (deg * 100.0);
        double dec = deg + (min / 60.0);
        if (hemi == 'S' || hemi == 'W') dec = -dec;
        return dec;
    }

    // Compute NMEA checksum (XOR of all chars between $ and *).
    bool verifyChecksum(const char *sentence) {
        if (sentence[0] != '$') return false;
        uint8_t cs = 0;
        const char *p = sentence + 1;
        while (*p && *p != '*') {
            cs ^= (uint8_t)*p;
            ++p;
        }
        if (*p != '*') return false;
        char buf[3] = { p[1], p[2], 0 };
        uint8_t expected = (uint8_t)strtoul(buf, nullptr, 16);
        return cs == expected;
    }

    // Strtok-style splitter that allows empty fields.
    char *nextField(char *&cursor) {
        if (!cursor) return nullptr;
        char *start = cursor;
        while (*cursor && *cursor != ',' && *cursor != '*') ++cursor;
        if (*cursor) {
            *cursor = 0;
            ++cursor;
        } else {
            cursor = nullptr;
        }
        return start;
    }
}

Sensors::Sensors()
    : _imu_ok(false), _baro_ok(false), _ground_alt_m(0.0f), _nmea_idx(0) {
    memset(&_last_gps, 0, sizeof(_last_gps));
    memset(_nmea_buf, 0, sizeof(_nmea_buf));
}

bool Sensors::begin() {
    Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL, I2C_FREQ_HZ);

    // GPS UART
    GPS_SERIAL.begin(GPS_SERIAL_BAUD, SERIAL_8N1, PIN_GPS_RX, PIN_GPS_TX);

    _imu_ok  = initImu_();
    _baro_ok = initBaro_();

    return _imu_ok && _baro_ok;
}

bool Sensors::initImu_() {
    if (!g_imu.begin_I2C(IMU_I2C_ADDR, &Wire)) {
        return false;
    }
    // 32 g range gives us headroom for high-thrust motors.
    g_imu.setAccelRange(LSM6DSO32_ACCEL_RANGE_32_G);
    g_imu.setGyroRange(LSM6DS_GYRO_RANGE_2000_DPS);
    g_imu.setAccelDataRate(LSM6DS_RATE_416_HZ);
    g_imu.setGyroDataRate(LSM6DS_RATE_416_HZ);
    return true;
}

bool Sensors::initBaro_() {
    if (!g_baro.begin_I2C(BARO_I2C_ADDR, &Wire)) {
        return false;
    }
    // Highest oversampling for altitude resolution; rocket dynamics are
    // dominated by accel, so a slightly slower baro is fine.
    g_baro.setTemperatureOversampling(BMP3_OVERSAMPLING_2X);
    g_baro.setPressureOversampling(BMP3_OVERSAMPLING_8X);
    g_baro.setIIRFilterCoeff(BMP3_IIR_FILTER_COEFF_3);
    g_baro.setOutputDataRate(BMP3_ODR_50_HZ);
    return true;
}

bool Sensors::readImu(ImuSample &out) {
    if (!_imu_ok) return false;

    sensors_event_t a, g, t;
    if (!g_imu.getEvent(&a, &g, &t)) return false;

    out.t_ms   = millis();
    out.ax     = a.acceleration.x;
    out.ay     = a.acceleration.y;
    out.az     = a.acceleration.z;
    out.gx     = g.gyro.x;
    out.gy     = g.gyro.y;
    out.gz     = g.gyro.z;
    out.temp_c = t.temperature;
    out.valid  = true;
    return true;
}

bool Sensors::readBaro(BaroSample &out) {
    if (!_baro_ok) return false;
    if (!g_baro.performReading()) return false;

    out.t_ms        = millis();
    out.pressure_pa = g_baro.pressure;
    out.temp_c      = g_baro.temperature;
    out.altitude_m  = pressureToAltitude_(out.pressure_pa);
    out.valid       = true;
    return true;
}

float Sensors::pressureToAltitude_(float pa) {
    // Inverted ISA barometric formula (troposphere, < 11 km):
    //   h = (T0 / L) * (1 - (P/P0)^(R*L/g))
    const float exponent = (R_SPECIFIC_AIR * LAPSE_RATE_K_PER_M) / G0;
    return (SEA_LEVEL_TEMP_K / LAPSE_RATE_K_PER_M) *
           (1.0f - powf(pa / SEA_LEVEL_PRESSURE_PA, exponent));
}

void Sensors::pumpGps() {
    while (GPS_SERIAL.available()) {
        char c = (char)GPS_SERIAL.read();
        parseNmea_(c);
    }
}

void Sensors::parseNmea_(char c) {
    if (c == '\r') return;
    if (c == '\n') {
        if (_nmea_idx > 0) {
            _nmea_buf[_nmea_idx] = 0;
            if (verifyChecksum(_nmea_buf)) {
                if (strncmp(_nmea_buf + 3, "GGA", 3) == 0 ||
                    strncmp(_nmea_buf + 3, "RMC", 3) == 0) {
                    if (_nmea_buf[3] == 'G') parseGGA_(_nmea_buf);
                    else                     parseRMC_(_nmea_buf);
                }
            }
            _nmea_idx = 0;
        }
        return;
    }
    if (_nmea_idx < sizeof(_nmea_buf) - 1) {
        _nmea_buf[_nmea_idx++] = c;
    } else {
        // overflow -> reset
        _nmea_idx = 0;
    }
}

bool Sensors::parseGGA_(const char *sentence) {
    // $GxGGA,hhmmss.ss,lat,N,lon,E,fix,sats,hdop,alt,M,...
    char buf[96];
    strncpy(buf, sentence, sizeof(buf));
    buf[sizeof(buf) - 1] = 0;

    char *cursor = buf;
    nextField(cursor);                       // talker+GGA
    nextField(cursor);                       // time
    char *lat   = nextField(cursor);
    char *latH  = nextField(cursor);
    char *lon   = nextField(cursor);
    char *lonH  = nextField(cursor);
    char *fix   = nextField(cursor);
    char *sats  = nextField(cursor);
    char *hdop  = nextField(cursor);
    char *alt   = nextField(cursor);

    if (!fix) return false;
    int fixq = atoi(fix);

    _last_gps.t_ms          = millis();
    _last_gps.fix           = fixq > 0;
    _last_gps.satellites    = sats ? (uint8_t)atoi(sats) : 0;
    _last_gps.hdop          = hdop ? (float)atof(hdop)   : 99.9f;

    if (lat && latH && *lat) {
        _last_gps.latitude_deg = nmeaToDecimal(lat, *latH);
    }
    if (lon && lonH && *lon) {
        _last_gps.longitude_deg = nmeaToDecimal(lon, *lonH);
    }
    if (alt && *alt) {
        _last_gps.altitude_m = (float)atof(alt);
    }
    return true;
}

bool Sensors::parseRMC_(const char *sentence) {
    // $GxRMC,time,status,lat,N,lon,E,speed_kn,course,date,...
    char buf[96];
    strncpy(buf, sentence, sizeof(buf));
    buf[sizeof(buf) - 1] = 0;

    char *cursor = buf;
    nextField(cursor);                       // talker+RMC
    nextField(cursor);                       // time
    char *status = nextField(cursor);        // A=valid, V=void
    nextField(cursor); nextField(cursor);    // lat, latH
    nextField(cursor); nextField(cursor);    // lon, lonH
    char *speed  = nextField(cursor);
    char *course = nextField(cursor);

    if (!status || *status != 'A') return false;

    if (speed && *speed) {
        // knots -> m/s
        _last_gps.speed_ms = (float)atof(speed) * 0.514444f;
    }
    if (course && *course) {
        _last_gps.course_deg = (float)atof(course);
    }
    return true;
}

bool Sensors::readGps(GpsSample &out) {
    out = _last_gps;
    return _last_gps.fix;
}

bool Sensors::calibrateGround(uint32_t duration_ms) {
    if (!_baro_ok) return false;
    uint32_t start = millis();
    double sum = 0.0;
    uint32_t n = 0;
    while ((millis() - start) < duration_ms) {
        BaroSample s;
        if (readBaro(s)) {
            sum += s.altitude_m;
            ++n;
        }
        delay(20);
    }
    if (n < 10) return false;
    _ground_alt_m = (float)(sum / (double)n);
    return true;
}
