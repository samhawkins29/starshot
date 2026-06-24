// =============================================================================
// Starshot - Telemetry / LoRa implementation
// =============================================================================

#include "telemetry.h"
#include "config.h"

#include <Arduino.h>
#include <SPI.h>
#include <LoRa.h>
#include <math.h>
#include <string.h>

uint16_t crc16_ccitt(const uint8_t *data, size_t len) {
    uint16_t crc = 0xFFFF;
    for (size_t i = 0; i < len; ++i) {
        crc ^= (uint16_t)data[i] << 8;
        for (int b = 0; b < 8; ++b) {
            if (crc & 0x8000) crc = (crc << 1) ^ 0x1021;
            else              crc = (crc << 1);
        }
    }
    return crc;
}

Telemetry::Telemetry() : _ok(false), _last_rssi(0) {}

bool Telemetry::begin() {
    SPI.begin(PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI, PIN_LORA_CS);
    LoRa.setPins(PIN_LORA_CS, PIN_LORA_RST, PIN_LORA_DIO0);

    if (!LoRa.begin(LORA_FREQ_HZ)) {
        _ok = false;
        return false;
    }
    LoRa.setSpreadingFactor(LORA_SPREADING_FACTOR);
    LoRa.setSignalBandwidth(LORA_BANDWIDTH);
    LoRa.setCodingRate4(LORA_CODING_RATE);
    LoRa.setPreambleLength(LORA_PREAMBLE_LEN);
    LoRa.setSyncWord(LORA_SYNC_WORD);
    LoRa.setTxPower(LORA_TX_POWER_DBM);
    LoRa.enableCrc();
    _ok = true;
    return true;
}

namespace {
    // Scale-and-clamp helpers -- convert a float into a fixed-width integer
    // packed field, saturating at the int range.
    int16_t saturate_i16(float v) {
        if (v >  32767.0f) return  32767;
        if (v < -32768.0f) return -32768;
        return (int16_t)lroundf(v);
    }
    int8_t saturate_i8(float v) {
        if (v >  127.0f) return  127;
        if (v < -128.0f) return -128;
        return (int8_t)lroundf(v);
    }
    uint8_t saturate_u8(float v) {
        if (v > 255.0f) return 255;
        if (v <   0.0f) return 0;
        return (uint8_t)lroundf(v);
    }
    void put_u8 (uint8_t *&p, uint8_t  v) { *p++ = v; }
    void put_u16(uint8_t *&p, uint16_t v) { *p++ = v & 0xFF; *p++ = (v >> 8) & 0xFF; }
    void put_i16(uint8_t *&p, int16_t  v) { put_u16(p, (uint16_t)v); }
    void put_u32(uint8_t *&p, uint32_t v) {
        *p++ =  v        & 0xFF;
        *p++ = (v >>  8) & 0xFF;
        *p++ = (v >> 16) & 0xFF;
        *p++ = (v >> 24) & 0xFF;
    }
    void put_i32(uint8_t *&p, int32_t v)  { put_u32(p, (uint32_t)v); }
}

size_t Telemetry::buildPacket(const TelemetrySnapshot &s, uint8_t out[26]) {
    uint8_t *p = out;

    // Field 0: state (1 byte; high nibble carries a magic 0xA so the ground
    // station can re-sync after a corrupted byte stream). State enum lives in
    // the low nibble.
    *p++ = (uint8_t)(TELEM_MAGIC_NIBBLE | ((uint8_t)s.state & 0x0F));

    // time_ms
    put_u32(p, s.t_ms);

    // lat / lon, scaled by 1e7 (~1 cm resolution)
    int32_t lat_e7 = (int32_t)lround(s.latitude_deg  * 1e7);
    int32_t lon_e7 = (int32_t)lround(s.longitude_deg * 1e7);
    put_i32(p, lat_e7);
    put_i32(p, lon_e7);

    // altitudes
    put_i16(p, saturate_i16(s.altitude_baro_m));
    put_i16(p, saturate_i16(s.altitude_gps_m));

    // velocity in cm/s
    put_i16(p, saturate_i16(s.velocity_ms * 100.0f));

    // accel in hundredths of g
    put_i16(p, saturate_i16((s.acceleration_ms2 / G0) * 100.0f));

    // temperature
    put_u8(p, (uint8_t)saturate_i8(s.temperature_c));

    // battery percent: assume 1S Li-ion 3.0..4.2V
    float pct = (s.battery_v - 3.0f) / (4.2f - 3.0f) * 100.0f;
    put_u8(p, saturate_u8(pct));

    // flags
    uint8_t f = 0;
    if (s.gps_fix)          f |= TELEM_FLAG_GPS_FIX;
    if (s.armed)            f |= TELEM_FLAG_ARMED;
    if (s.drogue_deployed)  f |= TELEM_FLAG_DROGUE_DEPLOYED;
    if (s.main_deployed)    f |= TELEM_FLAG_MAIN_DEPLOYED;
    if (s.pyro_cont_drogue) f |= TELEM_FLAG_PYRO_CONT_D;
    if (s.pyro_cont_main)   f |= TELEM_FLAG_PYRO_CONT_M;
    if (s.sd_ok)            f |= TELEM_FLAG_SD_OK;
    if (s.battery_v < 3.4f) f |= TELEM_FLAG_LOWBATT;
    put_u8(p, f);

    // CRC over the 24 payload bytes (everything before the CRC field).
    uint16_t crc = crc16_ccitt(out, TELEM_PAYLOAD_SIZE);
    put_u16(p, crc);

    return (size_t)(p - out);
}

bool Telemetry::send(const uint8_t *packet, size_t len) {
    if (!_ok) return false;
    if (LoRa.beginPacket() == 0) return false;
    LoRa.write(packet, len);
    return LoRa.endPacket() != 0;
}

bool Telemetry::poll(uint8_t &cmd_out) {
    if (!_ok) return false;
    int sz = LoRa.parsePacket();
    if (sz <= 0) return false;
    _last_rssi = LoRa.packetRssi();
    if (LoRa.available()) {
        cmd_out = (uint8_t)LoRa.read();
        // discard the rest -- our uplink is single-byte commands
        while (LoRa.available()) LoRa.read();
        return true;
    }
    return false;
}
