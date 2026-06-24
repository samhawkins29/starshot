// =============================================================================
// Starshot - Data logger implementation
// =============================================================================

#include "data_logger.h"
#include "config.h"

#include <SPI.h>
#include <SD.h>
#include <stdio.h>
#include <string.h>

namespace {
    const char *kCsvHeader =
        "t_ms,state,"
        "ax,ay,az,gx,gy,gz,imu_temp_c,"
        "press_pa,baro_temp_c,baro_alt_m,"
        "kf_alt_m,kf_vel_ms,"
        "gps_lat,gps_lon,gps_alt_m,gps_speed_ms,gps_sats,gps_hdop,gps_fix,"
        "battery_v\n";
}

DataLogger::DataLogger() : _ok(false), _buf_used(0) {
    _filename[0] = 0;
    _buf[0] = 0;
}

bool DataLogger::begin() {
    if (!SD.begin(PIN_SD_CS)) {
        _ok = false;
        return false;
    }

    if (!SD.exists("/flights")) {
        SD.mkdir("/flights");
    }

    // Pick the next available flightNNN.csv slot.
    int idx = 0;
    while (idx < 999) {
        snprintf(_filename, sizeof(_filename), "/flights/flight%03d.csv", idx);
        if (!SD.exists(_filename)) break;
        ++idx;
    }
    if (idx >= 999) {
        _ok = false;
        return false;
    }

    File f = SD.open(_filename, FILE_WRITE);
    if (!f) {
        _ok = false;
        return false;
    }
    f.print(kCsvHeader);
    f.close();
    _ok = true;
    return true;
}

void DataLogger::appendLine_(const char *line) {
    size_t n = strlen(line);
    if (_buf_used + n + 1 >= sizeof(_buf)) {
        flushBuffer_();
    }
    memcpy(_buf + _buf_used, line, n);
    _buf_used += n;
    _buf[_buf_used] = 0;
}

void DataLogger::flushBuffer_() {
    if (!_ok || _buf_used == 0) return;
    File f = SD.open(_filename, FILE_APPEND);
    if (!f) return;
    f.write((const uint8_t *)_buf, _buf_used);
    f.close();
    _buf_used = 0;
}

void DataLogger::flush() { flushBuffer_(); }

void DataLogger::log(uint32_t t_ms,
                     FlightState state,
                     const ImuSample  *imu,
                     const BaroSample *baro,
                     const GpsSample  *gps,
                     float altitude_kf,
                     float velocity_kf,
                     float battery_v) {
    if (!_ok) return;

    char line[LOG_LINE_MAX];
    int n = snprintf(line, sizeof(line),
        "%lu,%s,"
        "%.3f,%.3f,%.3f,%.4f,%.4f,%.4f,%.2f,"
        "%.2f,%.2f,%.2f,"
        "%.2f,%.2f,"
        "%.7f,%.7f,%.2f,%.2f,%u,%.2f,%d,"
        "%.2f\n",
        (unsigned long)t_ms,
        flightStateName(state),
        imu  ? imu->ax     : 0.0,  imu  ? imu->ay     : 0.0,  imu  ? imu->az     : 0.0,
        imu  ? imu->gx     : 0.0,  imu  ? imu->gy     : 0.0,  imu  ? imu->gz     : 0.0,
        imu  ? imu->temp_c : 0.0,
        baro ? baro->pressure_pa : 0.0,
        baro ? baro->temp_c      : 0.0,
        baro ? baro->altitude_m  : 0.0,
        altitude_kf, velocity_kf,
        gps ? gps->latitude_deg  : 0.0,
        gps ? gps->longitude_deg : 0.0,
        gps ? gps->altitude_m    : 0.0,
        gps ? gps->speed_ms      : 0.0,
        gps ? (unsigned)gps->satellites : 0u,
        gps ? gps->hdop          : 0.0,
        gps ? (gps->fix ? 1 : 0) : 0,
        battery_v);
    if (n > 0) appendLine_(line);
}

void DataLogger::event(uint32_t t_ms, const char *tag) {
    if (!_ok) return;
    char line[64];
    int n = snprintf(line, sizeof(line),
                     "# EVENT %lu %s\n", (unsigned long)t_ms, tag);
    if (n > 0) appendLine_(line);
    flushBuffer_();   // events always force a flush
}

void DataLogger::end() {
    flushBuffer_();
    _ok = false;
}
