// =============================================================================
// Starshot - SD card flight data recorder
// =============================================================================
// Logs everything we can measure to an SD card as CSV. CSV is chosen over a
// binary format on purpose: post-flight analysis happens in Excel/pandas/Julia
// and we don't want to fight a custom parser at 2 AM after a launch day.
// Performance is fine -- BMP/IMU sample rates produce roughly 50 KB/min.
// =============================================================================

#ifndef STARSHOT_DATA_LOGGER_H
#define STARSHOT_DATA_LOGGER_H

#include <Arduino.h>
#include <stdint.h>
#include "state_machine.h"
#include "sensors.h"

class DataLogger {
public:
    DataLogger();

    // Mounts SD card and opens a new log file at /flights/flightNNN.csv where
    // NNN is the next free index. Writes the CSV header.
    bool begin();

    bool ok() const { return _ok; }
    const char *filename() const { return _filename; }

    // Write a single CSV row. Each component may be null (will write empty).
    // The logger maintains its own line buffer and flushes after
    // LOG_BUFFER_LINES writes or on flush() / state transitions.
    void log(uint32_t t_ms,
             FlightState state,
             const ImuSample  *imu,
             const BaroSample *baro,
             const GpsSample  *gps,
             float altitude_kf,
             float velocity_kf,
             float battery_v);

    // Force a flush -- called from the state machine on transitions so we
    // don't lose data if power is cut by an event downstream.
    void flush();

    // Append a free-form event marker (e.g., "DEPLOY_DROGUE", "ABORT_CMD").
    void event(uint32_t t_ms, const char *tag);

    // Close the log file (call before reset / power off).
    void end();

private:
    bool   _ok;
    char   _filename[32];
    char   _buf[2048];     // line buffer
    size_t _buf_used;
    void   appendLine_(const char *line);
    void   flushBuffer_();
};

#endif // STARSHOT_DATA_LOGGER_H
