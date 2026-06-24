// =============================================================================
// Starshot - Telemetry / LoRa link
// =============================================================================
// Packs the flight computer's state into a 24-byte binary packet and
// transmits it on 915 MHz at the rate appropriate for the current flight
// state. Also handles a tiny uplink: ground station can send disarm / abort
// commands back to the rocket while it's on the pad.
// =============================================================================

#ifndef STARSHOT_TELEMETRY_H
#define STARSHOT_TELEMETRY_H

#include <stdint.h>
#include "state_machine.h"

struct TelemetrySnapshot {
    uint32_t    t_ms;
    FlightState state;
    double      latitude_deg;
    double      longitude_deg;
    float       altitude_baro_m;   // meters AGL
    float       altitude_gps_m;    // meters MSL
    float       velocity_ms;
    float       acceleration_ms2;
    float       temperature_c;
    float       battery_v;
    bool        gps_fix;
    bool        armed;
    bool        drogue_deployed;
    bool        main_deployed;
    bool        pyro_cont_drogue;
    bool        pyro_cont_main;
    bool        sd_ok;
};

// CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF). Reused by ground station.
uint16_t crc16_ccitt(const uint8_t *data, size_t len);

class Telemetry {
public:
    Telemetry();

    bool begin();    // brings up SX127x; returns false on radio failure

    // Build a 26-byte packet (24 payload + 2 CRC) from a snapshot.
    // Returns the byte count written.
    size_t buildPacket(const TelemetrySnapshot &s, uint8_t out[26]);

    // Send a packet (blocking; SF9 + 24 B payload runs ~150 ms airtime).
    bool send(const uint8_t *packet, size_t len);

    // Check for a downlink command. Returns true if a command byte is ready.
    bool poll(uint8_t &cmd_out);

    // Optional: report last RSSI of received packet (for ground-side display
    // when echoing back to the rocket).
    int  lastRssi() const { return _last_rssi; }

private:
    bool _ok;
    int  _last_rssi;
};

// Downlink command codes
enum TelemCommand : uint8_t {
    CMD_NONE       = 0x00,
    CMD_DISARM     = 0xD0,
    CMD_ARM        = 0xA1,
    CMD_ABORT      = 0xAB,
    CMD_PING       = 0x70,
    CMD_DEPLOY_NOW = 0xDE,    // ground-commanded chute deploy (emergency)
};

#endif // STARSHOT_TELEMETRY_H
