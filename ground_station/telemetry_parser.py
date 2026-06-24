"""
Starshot ground station: telemetry packet parser.

Mirrors the binary packet format defined in
firmware/flight_computer/config.h. The flight computer transmits a 26-byte
little-endian packet (24 payload + 2 CRC) at 0.2 - 10 Hz depending on flight
state.

Layout:
  off  size  field
   0   1     state byte: high nibble = magic 0xA, low nibble = FlightState
   1   4     uint32  time_ms
   5   4     int32   lat * 1e7
   9   4     int32   lon * 1e7
  13   2     int16   altitude_baro_m (AGL)
  15   2     int16   altitude_gps_m (MSL)
  17   2     int16   velocity_cms (cm/s)
  19   2     int16   accel_cg (hundredths of g)
  21   1     int8    temperature_c
  22   1     uint8   battery_pct
  23   1     uint8   flags
  24   2     uint16  CRC-16/CCITT-FALSE over bytes 0..23
"""

from __future__ import annotations

import struct
from dataclasses import dataclass, asdict
from enum import IntEnum
from typing import Optional


PAYLOAD_SIZE = 24
PACKET_SIZE = 26
MAGIC_NIBBLE = 0xA0


class FlightState(IntEnum):
    BOOT = 0
    PAD = 1
    ARMED = 2
    BOOST = 3
    COAST = 4
    APOGEE = 5
    DROGUE_DESCENT = 6
    MAIN_DESCENT = 7
    LANDED = 8
    ABORT = 9

    @property
    def label(self) -> str:
        return {
            FlightState.BOOT: "BOOT",
            FlightState.PAD: "PAD",
            FlightState.ARMED: "ARMED",
            FlightState.BOOST: "BOOST",
            FlightState.COAST: "COAST",
            FlightState.APOGEE: "APOGEE",
            FlightState.DROGUE_DESCENT: "DROGUE",
            FlightState.MAIN_DESCENT: "MAIN",
            FlightState.LANDED: "LANDED",
            FlightState.ABORT: "ABORT",
        }[self]


# Flag bit masks (keep in sync with config.h)
FLAG_GPS_FIX = 0x01
FLAG_ARMED = 0x02
FLAG_DROGUE = 0x04
FLAG_MAIN = 0x08
FLAG_PYRO_CONT_D = 0x10
FLAG_PYRO_CONT_M = 0x20
FLAG_SD_OK = 0x40
FLAG_LOWBATT = 0x80


@dataclass
class TelemetryFrame:
    state: FlightState
    t_ms: int
    latitude_deg: float
    longitude_deg: float
    altitude_baro_m: int
    altitude_gps_m: int
    velocity_ms: float
    acceleration_g: float
    temperature_c: int
    battery_pct: int
    gps_fix: bool
    armed: bool
    drogue_deployed: bool
    main_deployed: bool
    pyro_cont_drogue: bool
    pyro_cont_main: bool
    sd_ok: bool
    low_batt: bool
    rssi_dbm: Optional[int] = None

    def to_csv_row(self) -> list:
        return [
            self.t_ms,
            self.state.label,
            f"{self.latitude_deg:.7f}",
            f"{self.longitude_deg:.7f}",
            self.altitude_baro_m,
            self.altitude_gps_m,
            f"{self.velocity_ms:.2f}",
            f"{self.acceleration_g:.2f}",
            self.temperature_c,
            self.battery_pct,
            int(self.gps_fix),
            int(self.armed),
            int(self.drogue_deployed),
            int(self.main_deployed),
            int(self.pyro_cont_drogue),
            int(self.pyro_cont_main),
            int(self.sd_ok),
            int(self.low_batt),
            self.rssi_dbm if self.rssi_dbm is not None else "",
        ]

    @staticmethod
    def csv_header() -> list:
        return [
            "t_ms", "state", "lat", "lon", "alt_baro_m", "alt_gps_m",
            "vel_ms", "accel_g", "temp_c", "battery_pct",
            "gps_fix", "armed", "drogue", "main", "pyro_d", "pyro_m",
            "sd_ok", "low_batt", "rssi_dbm",
        ]

    def as_dict(self) -> dict:
        d = asdict(self)
        d["state"] = self.state.label
        return d


def crc16_ccitt(data: bytes) -> int:
    """CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, no XOR-out, no reflect).

    Matches firmware/telemetry.cpp::crc16_ccitt.
    """
    crc = 0xFFFF
    for b in data:
        crc ^= (b & 0xFF) << 8
        for _ in range(8):
            if crc & 0x8000:
                crc = ((crc << 1) ^ 0x1021) & 0xFFFF
            else:
                crc = (crc << 1) & 0xFFFF
    return crc & 0xFFFF


class ParseError(Exception):
    pass


def parse_packet(buf: bytes, rssi_dbm: Optional[int] = None) -> TelemetryFrame:
    """Parse a 26-byte telemetry packet. Raises ParseError on bad CRC / size."""
    if len(buf) != PACKET_SIZE:
        raise ParseError(f"expected {PACKET_SIZE} bytes, got {len(buf)}")

    expected_crc = struct.unpack_from("<H", buf, PAYLOAD_SIZE)[0]
    actual_crc = crc16_ccitt(buf[:PAYLOAD_SIZE])
    if expected_crc != actual_crc:
        raise ParseError(
            f"CRC mismatch (got 0x{expected_crc:04x}, "
            f"expected 0x{actual_crc:04x})"
        )

    state_byte = buf[0]
    if (state_byte & 0xF0) != MAGIC_NIBBLE:
        raise ParseError(f"bad magic nibble (state byte 0x{state_byte:02x})")
    state_val = state_byte & 0x0F
    try:
        state = FlightState(state_val)
    except ValueError:
        raise ParseError(f"unknown flight state {state_val}")

    t_ms = struct.unpack_from("<I", buf, 1)[0]
    lat_e7 = struct.unpack_from("<i", buf, 5)[0]
    lon_e7 = struct.unpack_from("<i", buf, 9)[0]
    alt_baro = struct.unpack_from("<h", buf, 13)[0]
    alt_gps = struct.unpack_from("<h", buf, 15)[0]
    vel_cms = struct.unpack_from("<h", buf, 17)[0]
    accel_cg = struct.unpack_from("<h", buf, 19)[0]
    temp_c = struct.unpack_from("<b", buf, 21)[0]
    battery_pct = buf[22]
    flags = buf[23]

    return TelemetryFrame(
        state=state,
        t_ms=t_ms,
        latitude_deg=lat_e7 / 1e7,
        longitude_deg=lon_e7 / 1e7,
        altitude_baro_m=alt_baro,
        altitude_gps_m=alt_gps,
        velocity_ms=vel_cms / 100.0,
        acceleration_g=accel_cg / 100.0,
        temperature_c=temp_c,
        battery_pct=battery_pct,
        gps_fix=bool(flags & FLAG_GPS_FIX),
        armed=bool(flags & FLAG_ARMED),
        drogue_deployed=bool(flags & FLAG_DROGUE),
        main_deployed=bool(flags & FLAG_MAIN),
        pyro_cont_drogue=bool(flags & FLAG_PYRO_CONT_D),
        pyro_cont_main=bool(flags & FLAG_PYRO_CONT_M),
        sd_ok=bool(flags & FLAG_SD_OK),
        low_batt=bool(flags & FLAG_LOWBATT),
        rssi_dbm=rssi_dbm,
    )


def find_packet_in_stream(stream: bytearray) -> Optional[TelemetryFrame]:
    """Scan ``stream`` for the first valid packet, consuming bytes up to and
    including it. Returns ``None`` if no complete valid packet is present.

    Drops bytes that don't start with the magic nibble. This is how the GUI
    re-syncs after RF errors corrupt the byte boundary.
    """
    while len(stream) >= PACKET_SIZE:
        if (stream[0] & 0xF0) != MAGIC_NIBBLE:
            del stream[0]
            continue
        try:
            frame = parse_packet(bytes(stream[:PACKET_SIZE]))
            del stream[:PACKET_SIZE]
            return frame
        except ParseError:
            # bad packet -- advance one byte and try again
            del stream[0]
    return None


# -----------------------------------------------------------------------------
# self-test (round-trip a packet through the encoder & decoder)
# -----------------------------------------------------------------------------
def _build_packet_for_test(
    state: FlightState,
    t_ms: int,
    lat: float,
    lon: float,
    alt_b: int,
    alt_g: int,
    vel: float,
    accel: float,
    temp: int,
    batt: int,
    flags: int,
) -> bytes:
    buf = bytearray(PACKET_SIZE)
    buf[0] = MAGIC_NIBBLE | (int(state) & 0x0F)
    struct.pack_into("<I", buf, 1, t_ms)
    struct.pack_into("<i", buf, 5, int(round(lat * 1e7)))
    struct.pack_into("<i", buf, 9, int(round(lon * 1e7)))
    struct.pack_into("<h", buf, 13, alt_b)
    struct.pack_into("<h", buf, 15, alt_g)
    struct.pack_into("<h", buf, 17, int(round(vel * 100)))
    struct.pack_into("<h", buf, 19, int(round(accel * 100)))
    struct.pack_into("<b", buf, 21, temp)
    buf[22] = batt
    buf[23] = flags
    crc = crc16_ccitt(bytes(buf[:PAYLOAD_SIZE]))
    struct.pack_into("<H", buf, PAYLOAD_SIZE, crc)
    return bytes(buf)


if __name__ == "__main__":
    pkt = _build_packet_for_test(
        FlightState.COAST,
        t_ms=12345,
        lat=37.7749,
        lon=-122.4194,
        alt_b=512,
        alt_g=580,
        vel=98.7,
        accel=-1.2,
        temp=21,
        batt=87,
        flags=FLAG_GPS_FIX | FLAG_ARMED | FLAG_SD_OK,
    )
    f = parse_packet(pkt)
    assert f.state == FlightState.COAST
    assert f.t_ms == 12345
    assert abs(f.latitude_deg - 37.7749) < 1e-6
    assert abs(f.longitude_deg - -122.4194) < 1e-6
    assert f.altitude_baro_m == 512
    assert f.altitude_gps_m == 580
    assert abs(f.velocity_ms - 98.7) < 0.01
    assert abs(f.acceleration_g - -1.2) < 0.01
    assert f.battery_pct == 87
    assert f.gps_fix and f.armed and f.sd_ok
    print("telemetry_parser self-test OK")
