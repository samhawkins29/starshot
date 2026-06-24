// =============================================================================
// Starshot - Sensor abstraction layer
// =============================================================================
// Wraps the GPS, IMU, and barometer in a unified API. All readings carry a
// monotonic millisecond timestamp from millis() so downstream filters can do
// proper dt-based integration.
// =============================================================================

#ifndef STARSHOT_SENSORS_H
#define STARSHOT_SENSORS_H

#include <Arduino.h>
#include <stdint.h>

struct ImuSample {
    uint32_t t_ms;
    float ax, ay, az;       // m/s^2  (linear acceleration, body frame)
    float gx, gy, gz;       // rad/s  (angular rate, body frame)
    float temp_c;           // deg C  (from IMU die)
    bool  valid;
};

struct BaroSample {
    uint32_t t_ms;
    float pressure_pa;      // Pa
    float temp_c;           // deg C
    float altitude_m;       // meters above MSL, derived from ISA model
    bool  valid;
};

struct GpsSample {
    uint32_t t_ms;          // local timestamp on receipt
    uint32_t gps_time_ms;   // GPS time-of-week or epoch (ms)
    double   latitude_deg;
    double   longitude_deg;
    float    altitude_m;    // meters above MSL
    float    speed_ms;      // ground speed
    float    course_deg;    // course over ground
    float    hdop;
    uint8_t  satellites;
    bool     fix;           // 3D fix valid
};

class Sensors {
public:
    Sensors();

    // Bring up I2C, IMU, and barometer; UART for GPS. Returns false if any
    // critical sensor (IMU or baro) fails to respond.
    bool begin();

    // Pump GPS UART; should be called every loop() iteration (>=10 Hz).
    void pumpGps();

    // Read latest sample. Each returns true if a fresh reading was acquired.
    bool readImu(ImuSample &out);
    bool readBaro(BaroSample &out);
    bool readGps(GpsSample &out);

    // The barometer reports MSL altitude using sea-level pressure. To get AGL
    // we subtract the launch-pad MSL altitude captured at arming.
    void setGroundAltitude(float msl_m) { _ground_alt_m = msl_m; }
    float groundAltitude() const        { return _ground_alt_m; }

    // Calibration: average N seconds of ground readings. Sets ground altitude.
    bool calibrateGround(uint32_t duration_ms = 5000);

    // Status flags
    bool imuOk()  const { return _imu_ok;  }
    bool baroOk() const { return _baro_ok; }
    bool gpsHasFix() const { return _last_gps.fix; }

    const GpsSample &lastGps() const { return _last_gps; }

private:
    bool initImu_();
    bool initBaro_();
    void parseNmea_(char c);
    bool parseGGA_(const char *sentence);
    bool parseRMC_(const char *sentence);
    static float pressureToAltitude_(float pa);

    bool   _imu_ok;
    bool   _baro_ok;
    float  _ground_alt_m;
    GpsSample _last_gps;

    // NMEA line buffer
    char   _nmea_buf[96];
    size_t _nmea_idx;
};

#endif // STARSHOT_SENSORS_H
