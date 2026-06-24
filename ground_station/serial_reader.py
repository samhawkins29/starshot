"""
Starshot ground station: serial reader.

A laptop-side LoRa receiver (a second ESP32 or a USB LoRa dongle) is expected
to forward raw 26-byte telemetry packets over USB serial. The simplest receiver
firmware does exactly that: every time a packet is received, it writes the 26
bytes to USB serial as-is, optionally followed by an RSSI byte.

Two transport modes are supported:

  * RAW (default): just the 26-byte packets back-to-back. The
    ``find_packet_in_stream`` helper resyncs on the magic nibble.
  * FRAMED: each packet is wrapped as ``0x7E LEN PAYLOAD RSSI``, where LEN is
    a single byte equal to PACKET_SIZE+1. This gives us per-packet RSSI and
    extra resync robustness. The receiver firmware in the docs uses this.

The reader runs in its own thread and pushes parsed ``TelemetryFrame``s into a
``queue.Queue`` so the Tk GUI can drain it from the main thread.
"""

from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass
from typing import Optional

import serial

from telemetry_parser import (
    PACKET_SIZE,
    MAGIC_NIBBLE,
    TelemetryFrame,
    find_packet_in_stream,
    parse_packet,
    ParseError,
)


@dataclass
class ReaderStats:
    bytes_read: int = 0
    packets_ok: int = 0
    packets_bad: int = 0
    last_rssi_dbm: Optional[int] = None
    last_rx_t: float = 0.0


class SerialTelemetryReader:
    """Background thread that reads telemetry off a serial port.

    Args:
        port:    serial port (e.g. ``"COM5"`` on Windows, ``/dev/ttyUSB0``
                 on Linux).
        baud:    UART baud rate. Match your receiver firmware.
        framed:  if True, expect FRAMED transport (sentinel + length).
        out_queue: queue to push ``TelemetryFrame`` objects onto. If None,
                 a queue is created and exposed as ``self.queue``.
    """

    SENTINEL = 0x7E

    def __init__(
        self,
        port: str,
        baud: int = 115200,
        framed: bool = False,
        out_queue: Optional["queue.Queue[TelemetryFrame]"] = None,
    ) -> None:
        self.port = port
        self.baud = baud
        self.framed = framed
        self.queue: "queue.Queue[TelemetryFrame]" = out_queue or queue.Queue()
        self.stats = ReaderStats()

        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._serial: Optional[serial.Serial] = None
        self._lock = threading.Lock()

    # -------------------------------------------------------------------------
    # Lifecycle
    # -------------------------------------------------------------------------
    def start(self) -> None:
        if self._thread is not None:
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run, name="StarshotSerialReader", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._thread = None
        with self._lock:
            if self._serial is not None:
                try:
                    self._serial.close()
                except Exception:
                    pass
                self._serial = None

    # -------------------------------------------------------------------------
    # Uplink (ground -> rocket commands)
    # -------------------------------------------------------------------------
    def send_command(self, cmd_byte: int) -> bool:
        """Forward a single-byte uplink command via the receiver's USB ack
        channel. The receiver firmware listens for ``0x55 <cmd> 0xAA``."""
        with self._lock:
            if self._serial is None:
                return False
            try:
                self._serial.write(bytes([0x55, cmd_byte & 0xFF, 0xAA]))
                return True
            except serial.SerialException:
                return False

    # -------------------------------------------------------------------------
    # Internals
    # -------------------------------------------------------------------------
    def _run(self) -> None:
        backoff = 1.0
        while not self._stop.is_set():
            try:
                with self._lock:
                    self._serial = serial.Serial(
                        self.port, self.baud, timeout=0.1
                    )
                backoff = 1.0
                if self.framed:
                    self._loop_framed()
                else:
                    self._loop_raw()
            except serial.SerialException:
                # Port disappeared / not yet plugged in -- back off and retry.
                with self._lock:
                    if self._serial is not None:
                        try:
                            self._serial.close()
                        except Exception:
                            pass
                        self._serial = None
                if self._stop.wait(backoff):
                    return
                backoff = min(backoff * 1.5, 5.0)

    def _loop_raw(self) -> None:
        buf = bytearray()
        while not self._stop.is_set():
            assert self._serial is not None
            chunk = self._serial.read(PACKET_SIZE)
            if not chunk:
                continue
            buf.extend(chunk)
            self.stats.bytes_read += len(chunk)

            while True:
                frame = find_packet_in_stream(buf)
                if frame is None:
                    break
                self.stats.packets_ok += 1
                self.stats.last_rx_t = time.time()
                self.queue.put(frame)

    def _loop_framed(self) -> None:
        ser = self._serial
        assert ser is not None
        while not self._stop.is_set():
            b = ser.read(1)
            if not b:
                continue
            self.stats.bytes_read += 1
            if b[0] != self.SENTINEL:
                continue
            length = ser.read(1)
            if not length:
                continue
            n = length[0]
            self.stats.bytes_read += 1
            if n != PACKET_SIZE + 1:    # payload + RSSI byte
                continue
            payload = ser.read(n)
            if len(payload) != n:
                continue
            self.stats.bytes_read += n

            packet = payload[:PACKET_SIZE]
            rssi_raw = payload[PACKET_SIZE]
            # convert unsigned byte to signed -- LoRa RSSI is a negative dBm
            # value; our receiver sends it as 256 - abs(rssi)
            rssi_dbm = -(256 - rssi_raw) if rssi_raw > 127 else -rssi_raw

            try:
                frame = parse_packet(packet, rssi_dbm=rssi_dbm)
                self.stats.packets_ok += 1
                self.stats.last_rssi_dbm = rssi_dbm
                self.stats.last_rx_t = time.time()
                self.queue.put(frame)
            except ParseError:
                self.stats.packets_bad += 1


# -----------------------------------------------------------------------------
# CLI helper -- dump packets from a port
# -----------------------------------------------------------------------------
def _cli() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Starshot serial dump tool")
    parser.add_argument("--port", required=True, help="serial port")
    parser.add_argument("--baud", type=int, default=115200)
    parser.add_argument("--framed", action="store_true",
                        help="receiver uses FRAMED transport")
    args = parser.parse_args()

    reader = SerialTelemetryReader(args.port, args.baud, framed=args.framed)
    reader.start()
    print(f"reading {args.port} @ {args.baud}; Ctrl-C to quit")
    try:
        while True:
            try:
                f = reader.queue.get(timeout=1.0)
            except queue.Empty:
                continue
            print(
                f"t={f.t_ms:>8} ms  state={f.state.label:<7} "
                f"alt={f.altitude_baro_m:>5}m  v={f.velocity_ms:>+6.1f} m/s  "
                f"a={f.acceleration_g:>+5.1f} g  "
                f"lat={f.latitude_deg:.5f} lon={f.longitude_deg:.5f}  "
                f"batt={f.battery_pct}%  rssi={f.rssi_dbm}"
            )
    except KeyboardInterrupt:
        pass
    finally:
        reader.stop()


if __name__ == "__main__":
    _cli()
