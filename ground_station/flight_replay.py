"""
Starshot flight replay tool.

Reads a logged CSV (either the SD-card flight log from the rocket or the
ground-side telemetry log) and replays it through matplotlib for post-flight
analysis. Computes summary statistics: max altitude, max velocity, max
acceleration, time-to-apogee, descent rate under each chute.

Usage:
    python flight_replay.py path/to/flightNNN.csv
    python flight_replay.py --ground path/to/ground_log_*.csv
    python flight_replay.py --animate path/to/flightNNN.csv
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from dataclasses import dataclass
from typing import List, Optional, Tuple

import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation


@dataclass
class FlightRecord:
    t_s: List[float]
    state: List[str]
    altitude_m: List[float]
    velocity_ms: List[float]
    acceleration_ms2: List[float]
    accel_g: List[float]
    gps_lat: List[float]
    gps_lon: List[float]


def _read_rocket_csv(path: str) -> FlightRecord:
    """Read a CSV produced by data_logger.cpp on the rocket."""
    t_s, state, alt, vel, acc_ms2, acc_g = [], [], [], [], [], []
    lat, lon = [], []
    with open(path, newline="", encoding="utf-8") as fh:
        # File may contain '# EVENT ...' lines; csv.DictReader handles
        # these by including them as a single-key row, which we skip.
        reader = csv.DictReader((line for line in fh if not line.startswith("#")))
        for row in reader:
            try:
                t_s.append(int(row["t_ms"]) / 1000.0)
                state.append(row["state"])
                alt.append(float(row["kf_alt_m"]))
                vel.append(float(row["kf_vel_ms"]))
                # axial accel in m/s^2 (subtract gravity for inertial accel)
                ax = float(row["az"]) - 9.80665
                acc_ms2.append(ax)
                acc_g.append(ax / 9.80665)
                lat.append(float(row.get("gps_lat", 0) or 0))
                lon.append(float(row.get("gps_lon", 0) or 0))
            except (ValueError, KeyError):
                continue
    return FlightRecord(t_s, state, alt, vel, acc_ms2, acc_g, lat, lon)


def _read_ground_csv(path: str) -> FlightRecord:
    """Read a CSV produced by ground_station.py."""
    t_s, state, alt, vel, acc_g, lat, lon = [], [], [], [], [], [], []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            try:
                t_s.append(int(row["t_ms"]) / 1000.0)
                state.append(row["state"])
                alt.append(float(row["alt_baro_m"]))
                vel.append(float(row["vel_ms"]))
                acc_g.append(float(row["accel_g"]))
                lat.append(float(row["lat"]))
                lon.append(float(row["lon"]))
            except (ValueError, KeyError):
                continue
    acc_ms2 = [g * 9.80665 for g in acc_g]
    return FlightRecord(t_s, state, alt, vel, acc_ms2, acc_g, lat, lon)


def _summary(rec: FlightRecord) -> str:
    if not rec.t_s:
        return "(empty record)"
    apogee_idx = max(range(len(rec.altitude_m)), key=lambda i: rec.altitude_m[i])
    max_alt = rec.altitude_m[apogee_idx]
    max_v = max(rec.velocity_ms) if rec.velocity_ms else 0.0
    max_g = max(rec.accel_g) if rec.accel_g else 0.0
    t_apogee = rec.t_s[apogee_idx]
    t0 = rec.t_s[0]

    # descent rate under main: average of last 5 s of MAIN_DESCENT
    descent_main = _descent_rate(rec, "MAIN")
    descent_drogue = _descent_rate(rec, "DROGUE")

    return (
        "=== Flight summary ===\n"
        f"  duration:         {rec.t_s[-1] - t0:>8.1f} s\n"
        f"  max altitude:     {max_alt:>8.1f} m AGL\n"
        f"  max velocity:     {max_v:>8.1f} m/s "
        f"({max_v * 3.6:.1f} km/h, Mach {max_v / 343.0:.2f})\n"
        f"  max acceleration: {max_g:>8.2f} g\n"
        f"  time to apogee:   {t_apogee - t0:>8.1f} s\n"
        f"  drogue descent:   {descent_drogue:>8.2f} m/s\n"
        f"  main descent:     {descent_main:>8.2f} m/s\n"
    )


def _descent_rate(rec: FlightRecord, state_substr: str) -> float:
    samples = [v for s, v in zip(rec.state, rec.velocity_ms)
               if state_substr in s and v < 0]
    if not samples:
        return 0.0
    return sum(samples) / len(samples)


def _plot_static(rec: FlightRecord, out_path: Optional[str]) -> None:
    fig, axes = plt.subplots(3, 1, figsize=(10, 9), sharex=True)
    ax_alt, ax_vel, ax_acc = axes

    t = rec.t_s
    ax_alt.plot(t, rec.altitude_m, color="#3a86ff")
    ax_alt.set_ylabel("altitude (m AGL)")
    ax_alt.grid(True, alpha=0.3)
    ax_alt.set_title("Starshot flight profile")

    ax_vel.plot(t, rec.velocity_ms, color="#fb5607")
    ax_vel.axhline(0, color="#888", linewidth=0.5)
    ax_vel.set_ylabel("velocity (m/s)")
    ax_vel.grid(True, alpha=0.3)

    ax_acc.plot(t, rec.accel_g, color="#8338ec")
    ax_acc.axhline(0, color="#888", linewidth=0.5)
    ax_acc.set_ylabel("acceleration (g)")
    ax_acc.set_xlabel("time (s)")
    ax_acc.grid(True, alpha=0.3)

    # mark state transitions
    last = None
    for ti, st in zip(t, rec.state):
        if st != last:
            for ax in axes:
                ax.axvline(ti, color="#666", linestyle="--", linewidth=0.5,
                           alpha=0.5)
            ax_alt.text(ti, max(rec.altitude_m), st,
                        rotation=90, fontsize=7, color="#aaa",
                        verticalalignment="top")
            last = st

    plt.tight_layout()
    if out_path:
        plt.savefig(out_path, dpi=120)
        print(f"saved plot to {out_path}")
    else:
        plt.show()


def _animate(rec: FlightRecord) -> None:
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.set_xlim(rec.t_s[0], rec.t_s[-1])
    ax.set_ylim(0, max(rec.altitude_m) * 1.1)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("altitude (m AGL)")
    ax.grid(True, alpha=0.3)
    line, = ax.plot([], [], color="#3a86ff", linewidth=2)
    marker, = ax.plot([], [], "o", color="#ff5400")
    txt = ax.text(0.02, 0.95, "", transform=ax.transAxes,
                  family="monospace", verticalalignment="top",
                  bbox=dict(facecolor="white", alpha=0.7, edgecolor="none"))

    n = len(rec.t_s)
    step = max(1, n // 600)

    def update(i):
        i = min(i * step, n - 1)
        line.set_data(rec.t_s[:i + 1], rec.altitude_m[:i + 1])
        marker.set_data([rec.t_s[i]], [rec.altitude_m[i]])
        txt.set_text(
            f"t = {rec.t_s[i]:7.2f} s\n"
            f"state= {rec.state[i]}\n"
            f"alt  = {rec.altitude_m[i]:7.1f} m\n"
            f"vel  = {rec.velocity_ms[i]:+7.1f} m/s\n"
            f"acc  = {rec.accel_g[i]:+5.1f} g"
        )
        return line, marker, txt

    ani = FuncAnimation(fig, update, frames=n // step, interval=20, blit=True)
    plt.tight_layout()
    plt.show()
    return ani  # keep ref alive


def main() -> None:
    p = argparse.ArgumentParser(description="Starshot flight replay")
    p.add_argument("path", help="CSV file produced by SD logger or ground station")
    p.add_argument("--ground", action="store_true",
                   help="treat input as a ground-station CSV")
    p.add_argument("--animate", action="store_true",
                   help="show animated playback instead of a static plot")
    p.add_argument("--save", type=str, default=None,
                   help="save the static plot to this PNG instead of showing")
    p.add_argument("--quiet", action="store_true",
                   help="just print summary; don't open a plot window")
    args = p.parse_args()

    if not os.path.exists(args.path):
        print(f"file not found: {args.path}")
        sys.exit(1)

    if args.ground:
        rec = _read_ground_csv(args.path)
    else:
        rec = _read_rocket_csv(args.path)

    print(_summary(rec))

    if args.quiet:
        return
    if args.animate:
        _animate(rec)
    else:
        _plot_static(rec, args.save)


if __name__ == "__main__":
    main()
