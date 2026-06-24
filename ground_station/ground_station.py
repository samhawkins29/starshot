"""
Starshot ground station GUI.

Tkinter-based dashboard:
  - real-time altitude vs time plot
  - large numeric readouts for altitude, velocity, accel, battery
  - GPS map (lat/lon scatter, anchored on first fix)
  - flight state indicator with colored background
  - signal strength (RSSI), packet count, packet loss rate
  - audible state-transition alerts (Windows: winsound; cross-platform fallback)
  - all received packets logged to ground_log_YYYYMMDD_HHMMSS.csv
  - "Send Command" panel for uplink: ARM, DISARM, ABORT, DEPLOY NOW, PING

Run:
    python ground_station.py --port COM5 --baud 115200 [--framed]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import math
import os
import platform
import queue
import sys
import threading
import time
import tkinter as tk
from tkinter import ttk
from typing import List, Optional

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from serial_reader import SerialTelemetryReader
from telemetry_parser import (
    FlightState,
    TelemetryFrame,
)


# -----------------------------------------------------------------------------
# Audio alerts -- best-effort
# -----------------------------------------------------------------------------
def _beep(freq_hz: int, ms: int) -> None:
    try:
        if platform.system() == "Windows":
            import winsound
            winsound.Beep(freq_hz, ms)
        else:
            # ASCII bell as a tiny fallback
            sys.stdout.write("\a")
            sys.stdout.flush()
    except Exception:
        pass


def _state_alert(state: FlightState) -> None:
    """Fire-and-forget chime for a state transition."""
    notes = {
        FlightState.PAD:            (880, 80),
        FlightState.ARMED:          (1320, 200),
        FlightState.BOOST:          (1760, 60),
        FlightState.COAST:          (1480, 60),
        FlightState.APOGEE:         (2000, 120),
        FlightState.DROGUE_DESCENT: (1000, 200),
        FlightState.MAIN_DESCENT:   (800, 200),
        FlightState.LANDED:         (500, 600),
        FlightState.ABORT:          (2500, 800),
    }
    f, ms = notes.get(state, (1000, 80))
    threading.Thread(target=_beep, args=(f, ms), daemon=True).start()


# -----------------------------------------------------------------------------
# Color theme per state
# -----------------------------------------------------------------------------
STATE_COLOR = {
    FlightState.BOOT:            "#666666",
    FlightState.PAD:             "#3a86ff",
    FlightState.ARMED:           "#ffbe0b",
    FlightState.BOOST:           "#ff5400",
    FlightState.COAST:           "#fb5607",
    FlightState.APOGEE:          "#8338ec",
    FlightState.DROGUE_DESCENT:  "#3a0ca3",
    FlightState.MAIN_DESCENT:    "#0077b6",
    FlightState.LANDED:          "#2a9d8f",
    FlightState.ABORT:           "#d00000",
}


# Uplink command constants -- mirror config.h::TelemCommand
CMD_DISARM = 0xD0
CMD_ARM = 0xA1
CMD_ABORT = 0xAB
CMD_PING = 0x70
CMD_DEPLOY_NOW = 0xDE


class GroundStationApp:
    PLOT_WINDOW_S = 120          # rolling window of altitude history
    LOSS_WINDOW_S = 30           # window for packet rate / loss

    def __init__(self, port: str, baud: int, framed: bool) -> None:
        self.reader = SerialTelemetryReader(port, baud, framed=framed)

        self.root = tk.Tk()
        self.root.title("STARSHOT Ground Station")
        self.root.geometry("1280x780")
        self.root.configure(bg="#111")

        # CSV log
        ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        log_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "logs")
        os.makedirs(log_dir, exist_ok=True)
        self.log_path = os.path.join(log_dir, f"ground_log_{ts}.csv")
        self.log_file = open(self.log_path, "w", newline="", encoding="utf-8")
        self.csv_writer = csv.writer(self.log_file)
        self.csv_writer.writerow(TelemetryFrame.csv_header())

        # State
        self.last_frame: Optional[TelemetryFrame] = None
        self.last_state: Optional[FlightState] = None
        self.altitude_history: List[tuple] = []   # (t_s, alt_m)
        self.gps_history: List[tuple] = []        # (lat, lon)
        self.recv_times: List[float] = []
        self.expected_period_s = 1.0              # updates as state changes

        self._build_ui()

        # kick off background reader and the GUI poll
        self.reader.start()
        self.root.after(50, self._poll_queue)
        self.root.after(500, self._refresh_stats)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # -------------------------------------------------------------------------
    # UI construction
    # -------------------------------------------------------------------------
    def _build_ui(self) -> None:
        bg = "#111"
        fg = "#eee"

        style = ttk.Style()
        style.theme_use("default")
        style.configure("TFrame", background=bg)
        style.configure("TLabel", background=bg, foreground=fg, font=("Segoe UI", 10))
        style.configure("Big.TLabel", background=bg, foreground=fg,
                        font=("Consolas", 24, "bold"))
        style.configure("State.TLabel", background=bg, foreground=fg,
                        font=("Segoe UI", 28, "bold"))
        style.configure("TButton", padding=6)

        root = ttk.Frame(self.root)
        root.pack(fill="both", expand=True, padx=8, pady=8)

        # left column: numerics + state
        left = ttk.Frame(root)
        left.pack(side="left", fill="y", padx=(0, 8))

        self.state_lbl = tk.Label(left, text="—", font=("Segoe UI", 28, "bold"),
                                  bg="#444", fg="white", width=14)
        self.state_lbl.pack(fill="x", pady=(0, 8))

        self.alt_lbl  = self._gauge(left, "Altitude (m AGL)", "0")
        self.vel_lbl  = self._gauge(left, "Velocity (m/s)", "0")
        self.acc_lbl  = self._gauge(left, "Accel (g)", "0")
        self.temp_lbl = self._gauge(left, "Temp (°C)", "—")
        self.batt_lbl = self._gauge(left, "Battery", "— %")
        self.rssi_lbl = self._gauge(left, "RSSI", "—")
        self.pkt_lbl  = self._gauge(left, "Packets / Loss", "0 / 0%")
        self.gps_lbl  = self._gauge(left, "GPS", "no fix")

        # flags row
        flag_frame = ttk.Frame(left)
        flag_frame.pack(fill="x", pady=(8, 0))
        self.flag_armed   = self._chip(flag_frame, "ARMED")
        self.flag_drogue  = self._chip(flag_frame, "DROGUE")
        self.flag_main    = self._chip(flag_frame, "MAIN")
        self.flag_pyrod   = self._chip(flag_frame, "PYRO-D")
        self.flag_pyrom   = self._chip(flag_frame, "PYRO-M")
        self.flag_sd      = self._chip(flag_frame, "SD")
        self.flag_lowbatt = self._chip(flag_frame, "LOW-BATT")

        # uplink
        cmd_frame = ttk.LabelFrame(left, text="Uplink command")
        cmd_frame.pack(fill="x", pady=(12, 0))
        ttk.Button(cmd_frame, text="ARM",        command=lambda: self._cmd(CMD_ARM)).pack(fill="x", padx=6, pady=2)
        ttk.Button(cmd_frame, text="DISARM",     command=lambda: self._cmd(CMD_DISARM)).pack(fill="x", padx=6, pady=2)
        ttk.Button(cmd_frame, text="PING",       command=lambda: self._cmd(CMD_PING)).pack(fill="x", padx=6, pady=2)
        ttk.Button(cmd_frame, text="DEPLOY NOW", command=lambda: self._cmd(CMD_DEPLOY_NOW)).pack(fill="x", padx=6, pady=2)
        ttk.Button(cmd_frame, text="ABORT",      command=lambda: self._cmd(CMD_ABORT)).pack(fill="x", padx=6, pady=2)

        # right column: plots
        right = ttk.Frame(root)
        right.pack(side="right", fill="both", expand=True)

        self.fig = Figure(figsize=(8, 6.5), facecolor="#111")
        self.ax_alt = self.fig.add_subplot(211)
        self.ax_map = self.fig.add_subplot(212)
        for ax in (self.ax_alt, self.ax_map):
            ax.set_facecolor("#111")
            for spine in ax.spines.values():
                spine.set_color("#666")
            ax.tick_params(colors="#aaa")
            ax.title.set_color("#eee")
            ax.xaxis.label.set_color("#aaa")
            ax.yaxis.label.set_color("#aaa")

        self.ax_alt.set_title("Altitude (m AGL)")
        self.ax_alt.set_xlabel("t (s)")
        self.alt_line, = self.ax_alt.plot([], [], color="#3a86ff", linewidth=2)

        self.ax_map.set_title("GPS track")
        self.ax_map.set_xlabel("longitude")
        self.ax_map.set_ylabel("latitude")
        self.gps_line, = self.ax_map.plot([], [], color="#fb5607",
                                          marker=".", markersize=3,
                                          linestyle="-", linewidth=1)
        self.gps_marker, = self.ax_map.plot([], [], color="white",
                                            marker="*", markersize=12)

        self.fig.tight_layout()
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)

        # status bar
        self.status_var = tk.StringVar(value=f"log -> {self.log_path}")
        ttk.Label(root, textvariable=self.status_var,
                  font=("Consolas", 9)).pack(side="bottom", fill="x")

    def _gauge(self, parent, label: str, value: str) -> tk.Label:
        wrap = ttk.Frame(parent)
        wrap.pack(fill="x", pady=2)
        ttk.Label(wrap, text=label, font=("Segoe UI", 9)).pack(anchor="w")
        v = tk.Label(wrap, text=value, font=("Consolas", 22, "bold"),
                     bg="#222", fg="#eee", anchor="e", padx=8)
        v.pack(fill="x")
        return v

    def _chip(self, parent, label: str) -> tk.Label:
        c = tk.Label(parent, text=label, font=("Segoe UI", 8, "bold"),
                     bg="#333", fg="#888", padx=6, pady=2, width=8)
        c.pack(side="left", padx=2, pady=2)
        return c

    # -------------------------------------------------------------------------
    # Frame handling
    # -------------------------------------------------------------------------
    def _on_frame(self, frame: TelemetryFrame) -> None:
        now = time.time()
        self.last_frame = frame
        self.recv_times.append(now)
        self.recv_times = [t for t in self.recv_times
                           if (now - t) <= self.LOSS_WINDOW_S]

        # log to disk
        try:
            self.csv_writer.writerow(frame.to_csv_row())
            self.log_file.flush()
        except Exception:
            pass

        # state transition?
        if frame.state != self.last_state:
            self.last_state = frame.state
            _state_alert(frame.state)
            self.expected_period_s = self._expected_period(frame.state)

        # altitude history (bounded to PLOT_WINDOW_S)
        t_s = frame.t_ms / 1000.0
        self.altitude_history.append((t_s, float(frame.altitude_baro_m)))
        cutoff = t_s - self.PLOT_WINDOW_S
        self.altitude_history = [
            p for p in self.altitude_history if p[0] >= cutoff
        ]

        if frame.gps_fix:
            self.gps_history.append((frame.latitude_deg, frame.longitude_deg))
            if len(self.gps_history) > 5000:
                self.gps_history = self.gps_history[-5000:]

        self._update_widgets()
        self._update_plots()

    @staticmethod
    def _expected_period(state: FlightState) -> float:
        if state == FlightState.LANDED:
            return 5.0
        if state in (FlightState.PAD, FlightState.ARMED):
            return 1.0
        return 0.1

    def _update_widgets(self) -> None:
        f = self.last_frame
        if f is None:
            return

        color = STATE_COLOR.get(f.state, "#444")
        self.state_lbl.configure(text=f.state.label, bg=color)

        self.alt_lbl.configure(text=f"{f.altitude_baro_m:>6}")
        self.vel_lbl.configure(text=f"{f.velocity_ms:>+6.1f}")
        self.acc_lbl.configure(text=f"{f.acceleration_g:>+5.1f}")
        self.temp_lbl.configure(text=f"{f.temperature_c}")
        self.batt_lbl.configure(text=f"{f.battery_pct} %")
        if f.rssi_dbm is not None:
            self.rssi_lbl.configure(text=f"{f.rssi_dbm} dBm")
        if f.gps_fix:
            self.gps_lbl.configure(
                text=f"{f.latitude_deg:.5f}, {f.longitude_deg:.5f}"
            )
        else:
            self.gps_lbl.configure(text="no fix")

        self._set_chip(self.flag_armed,   f.armed,            "#ffbe0b")
        self._set_chip(self.flag_drogue,  f.drogue_deployed,  "#8338ec")
        self._set_chip(self.flag_main,    f.main_deployed,    "#0077b6")
        self._set_chip(self.flag_pyrod,   f.pyro_cont_drogue, "#2a9d8f")
        self._set_chip(self.flag_pyrom,   f.pyro_cont_main,   "#2a9d8f")
        self._set_chip(self.flag_sd,      f.sd_ok,            "#2a9d8f")
        self._set_chip(self.flag_lowbatt, f.low_batt,         "#d00000")

    @staticmethod
    def _set_chip(chip: tk.Label, on: bool, color: str) -> None:
        chip.configure(bg=color if on else "#333",
                       fg="white" if on else "#777")

    def _update_plots(self) -> None:
        if self.altitude_history:
            xs, ys = zip(*self.altitude_history)
            self.alt_line.set_data(xs, ys)
            self.ax_alt.set_xlim(min(xs), max(max(xs), min(xs) + 1))
            ymin, ymax = min(ys), max(ys)
            pad = max((ymax - ymin) * 0.1, 5)
            self.ax_alt.set_ylim(ymin - pad, ymax + pad)

        if self.gps_history:
            lats, lons = zip(*self.gps_history)
            self.gps_line.set_data(lons, lats)
            self.gps_marker.set_data([lons[-1]], [lats[-1]])
            lat_pad = max((max(lats) - min(lats)) * 0.2, 1e-4)
            lon_pad = max((max(lons) - min(lons)) * 0.2, 1e-4)
            self.ax_map.set_xlim(min(lons) - lon_pad, max(lons) + lon_pad)
            self.ax_map.set_ylim(min(lats) - lat_pad, max(lats) + lat_pad)

        self.canvas.draw_idle()

    def _refresh_stats(self) -> None:
        # Compute packet rate / loss
        now = time.time()
        n = len(self.recv_times)
        rate = n / self.LOSS_WINDOW_S if n > 0 else 0.0
        # Loss vs expected: if state expects period T, expected count is W/T.
        expected = self.LOSS_WINDOW_S / max(self.expected_period_s, 0.05)
        loss = max(0.0, 100.0 * (1.0 - n / expected)) if expected > 0 else 0.0
        self.pkt_lbl.configure(text=f"{n} ({rate:.1f}/s, {loss:.0f}% loss)")

        # connection age
        last = self.recv_times[-1] if self.recv_times else 0
        if last and (now - last) < 5.0:
            conn = f"linked (last {now - last:.1f}s ago)"
        elif last:
            conn = f"NO LINK ({now - last:.0f}s since last packet)"
        else:
            conn = "waiting for first packet..."

        s = self.reader.stats
        self.status_var.set(
            f"{conn}   |  bytes={s.bytes_read} ok={s.packets_ok} "
            f"bad={s.packets_bad}   |  log -> {self.log_path}"
        )
        self.root.after(500, self._refresh_stats)

    # -------------------------------------------------------------------------
    # Event loop integration
    # -------------------------------------------------------------------------
    def _poll_queue(self) -> None:
        drained = 0
        while drained < 32:
            try:
                f = self.reader.queue.get_nowait()
            except queue.Empty:
                break
            self._on_frame(f)
            drained += 1
        self.root.after(50, self._poll_queue)

    def _cmd(self, cmd: int) -> None:
        ok = self.reader.send_command(cmd)
        self.status_var.set(
            f"sent command 0x{cmd:02X} ({'ok' if ok else 'FAILED — port not ready'})"
        )

    def _on_close(self) -> None:
        try:
            self.reader.stop()
        except Exception:
            pass
        try:
            self.log_file.close()
        except Exception:
            pass
        self.root.destroy()

    # -------------------------------------------------------------------------
    # Run
    # -------------------------------------------------------------------------
    def run(self) -> None:
        self.root.mainloop()


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Starshot ground station")
    p.add_argument("--port", required=True,
                   help="serial port of the LoRa receiver (e.g. COM5)")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--framed", action="store_true",
                   help="receiver firmware uses FRAMED transport")
    return p.parse_args()


def main() -> None:
    args = _parse_args()
    app = GroundStationApp(port=args.port, baud=args.baud, framed=args.framed)
    app.run()


if __name__ == "__main__":
    main()
