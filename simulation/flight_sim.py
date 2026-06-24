"""
Starshot 1D vertical flight simulator.

Models the rocket as a point mass moving vertically. Forces:
  * thrust (from a motor object; piecewise-linear thrust curve)
  * gravity (constant g0 -- altitude variation is < 0.1% over the trajectory)
  * aerodynamic drag (1/2 rho v^2 Cd A, sign opposite to velocity)
  * parachute drag (drogue + main, with main deployed at MAIN_DEPLOY_AGL)

Atmospheric density comes from the ISA model in atmosphere.py.

Why 1D?
  - For our flight profile (vertical launch, no significant wind, low speeds)
    the 1D approximation is within ~5% of a 6-DOF sim.
  - It runs instantly, is easy to reason about, and surfaces the dominant
    parameters (Cd, mass, motor impulse) so we can pick a motor without
    spinning up a full RocketPy model.

Usage:
    python flight_sim.py                # default rocket, compare all 4 motors
    python flight_sim.py --motor H180W-10A
    python flight_sim.py --compare H128W-14A H180W-10A I200W-14A I284W-14A
    python flight_sim.py --compare-drag  # drag-reduction sweep on I284W
    python flight_sim.py --mass 0.6 --cd 0.5 --area 0.0019 --motor H180W-10A
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Tuple

import math

import numpy as np

from atmosphere import G0, isa
from motor_data import MotorData, get as get_motor, list_motors


# -----------------------------------------------------------------------------
# Rocket configuration
# -----------------------------------------------------------------------------
@dataclass
class RocketConfig:
    dry_mass_kg: float           # mass without motor
    diameter_m: float            # body tube diameter
    cd: float                    # drag coefficient (powered/coast)
    cd_drogue: float             # drogue chute Cd
    drogue_area_m2: float        # drogue projected area
    cd_main: float               # main chute Cd
    main_area_m2: float          # main chute area
    main_deploy_agl_m: float     # altitude AGL to deploy main
    apogee_drogue_delay_s: float = 0.5   # event timer to drogue (charge delay)
    rail_length_m: float = 1.5           # launch rail length, for stability checks
    name: str = "Starshot Mk-I"
    num_fins: int = 4
    fin_area_m2: float = 0.0     # informational; Cd already lumps fin contribution

    @property
    def reference_area_m2(self) -> float:
        r = self.diameter_m / 2.0
        return math.pi * r * r


# Sensible default for the Phase 1 rocket: 4-inch tube, ~600 g dry, 60-cm main
# chute, 30-cm drogue.
DEFAULT_ROCKET = RocketConfig(
    dry_mass_kg=0.620,
    diameter_m=0.054,            # ~2.13" body tube
    cd=0.55,
    cd_drogue=0.80,
    drogue_area_m2=0.071,        # 30 cm dia disc
    cd_main=1.50,
    main_area_m2=0.282,          # 60 cm dia hemispherical
    main_deploy_agl_m=300.0,
)


# Motors shown when flight_sim.py is invoked with no arguments. Ordered by
# total impulse so the comparison plot reads left-to-right by performance.
DEFAULT_COMPARE_MOTORS = ("H128W-14A", "H180W-10A", "I284W-14A", "I200W-14A")


# -----------------------------------------------------------------------------
# Drag-reduction configurations
# -----------------------------------------------------------------------------
# Four points on the surface-finish / aero-cleanup curve. Cd values are
# rule-of-thumb estimates from amateur high-power rocketry literature:
#   - bare PETG print, sharp shoulders:                    ~0.45
#   - sanded + filler-primer, no shape change:             ~0.38
#   - + Von Karman nose + boat tail (76 mm body):          ~0.35
#   - + 54 mm body, 3 fins, minimal fin area (race trim):  ~0.30
# Dry masses scale with body size and fin count; the chute system is held
# constant across configs so descent doesn't dominate the comparison.
def _drag_config(name: str, diameter_m: float, cd: float, num_fins: int,
                 fin_area_m2: float, dry_mass_kg: float) -> RocketConfig:
    return RocketConfig(
        dry_mass_kg=dry_mass_kg,
        diameter_m=diameter_m,
        cd=cd,
        cd_drogue=DEFAULT_ROCKET.cd_drogue,
        drogue_area_m2=DEFAULT_ROCKET.drogue_area_m2,
        cd_main=DEFAULT_ROCKET.cd_main,
        main_area_m2=DEFAULT_ROCKET.main_area_m2,
        main_deploy_agl_m=DEFAULT_ROCKET.main_deploy_agl_m,
        num_fins=num_fins,
        fin_area_m2=fin_area_m2,
        name=name,
    )


DRAG_CONFIGS: Tuple[RocketConfig, ...] = (
    _drag_config("Stock",     0.076, 0.45, 4, 0.0192, 0.700),
    _drag_config("Smoothed",  0.076, 0.38, 4, 0.0192, 0.700),
    _drag_config("Optimized", 0.076, 0.35, 4, 0.0192, 0.720),
    _drag_config("Race",      0.054, 0.30, 3, 0.0084, 0.520),
)

DRAG_COMPARE_MOTOR = "I284W-14A"


# -----------------------------------------------------------------------------
# Simulation result type
# -----------------------------------------------------------------------------
@dataclass
class FlightResult:
    t: np.ndarray            # s
    altitude: np.ndarray     # m AGL
    velocity: np.ndarray     # m/s (positive up)
    acceleration: np.ndarray # m/s^2 (inertial; gravity already removed)
    thrust: np.ndarray       # N
    mass: np.ndarray         # kg
    mach: np.ndarray         # dimensionless
    state: List[str]         # event annotation per step

    motor: str
    rocket_name: str

    apogee_m: float
    apogee_t: float
    max_velocity_ms: float
    max_velocity_t: float
    max_accel_g: float
    max_mach: float
    burnout_t: float
    burnout_alt: float
    burnout_v: float
    main_deploy_t: Optional[float]
    landing_t: Optional[float]
    landing_v: Optional[float]
    rail_exit_v: float


# -----------------------------------------------------------------------------
# Simulator
# -----------------------------------------------------------------------------
def simulate(
    rocket: RocketConfig,
    motor: MotorData,
    *,
    launch_alt_msl_m: float = 0.0,
    dt: float = 0.005,
    t_max: float = 600.0,
    progress_cb: Optional[Callable[[float, float], None]] = None,
) -> FlightResult:
    """Run the 1D simulation. Stops on landing (altitude crosses 0 with v < 0)
    or when t exceeds ``t_max``."""

    # Pre-allocate arrays. We don't know the exact length yet, so over-size
    # then trim.
    n_max = int(t_max / dt) + 1
    t_arr   = np.zeros(n_max)
    h_arr   = np.zeros(n_max)
    v_arr   = np.zeros(n_max)
    a_arr   = np.zeros(n_max)
    F_arr   = np.zeros(n_max)
    m_arr   = np.zeros(n_max)
    M_arr   = np.zeros(n_max)
    state   = []

    h = 0.0
    v = 0.0
    on_rail = True
    main_deployed = False
    drogue_deployed = False
    apogee_h = 0.0
    apogee_t = 0.0
    drogue_arm_t: Optional[float] = None     # set when v crosses zero from +
    burnout_t = motor.burn_time_s
    burnout_alt = 0.0
    burnout_v = 0.0
    main_deploy_t: Optional[float] = None
    rail_exit_v = 0.0
    landing_t: Optional[float] = None
    landing_v: Optional[float] = None

    A_ref = rocket.reference_area_m2

    i = 0
    t = 0.0
    while t < t_max and i < n_max:
        # Mass = dry rocket + current motor mass.
        m = rocket.dry_mass_kg + motor.mass(t)

        F_thrust = motor.thrust(t)
        atmo = isa(launch_alt_msl_m + h)
        rho = atmo.density_kg_m3
        a_sound = atmo.speed_of_sound_ms

        # Aerodynamic drag (always opposes motion).
        v_abs = abs(v)
        F_drag_body = 0.5 * rho * v_abs * v * rocket.cd * A_ref  # signed
        F_drag = -F_drag_body

        # Parachute drag once deployed.
        F_chute = 0.0
        if drogue_deployed and v < 0:
            F_chute += -0.5 * rho * v_abs * v * rocket.cd_drogue * rocket.drogue_area_m2
        if main_deployed and v < 0:
            F_chute += -0.5 * rho * v_abs * v * rocket.cd_main * rocket.main_area_m2

        # Gravity.
        F_grav = -m * G0

        F_net = F_thrust + F_drag + F_chute + F_grav
        a = F_net / m

        # Don't allow the rocket to be pushed below the rail backwards before
        # liftoff -- thrust must exceed weight.
        if on_rail and v == 0.0 and F_thrust <= m * G0:
            a = 0.0

        # Detect rail clearance.
        if on_rail and h >= rocket.rail_length_m:
            on_rail = False
            rail_exit_v = v

        # Symplectic Euler integration: update v then h. For our timescales
        # and dt this is stable and accurate enough; RK4 wouldn't change the
        # result by more than a few cm of apogee.
        v_new = v + a * dt
        h_new = h + v_new * dt

        # Apogee detection (peak of trajectory)
        if h_new > apogee_h and t > burnout_t:
            apogee_h = h_new
            apogee_t = t

        # Apogee event -> arm drogue deployment (with charge delay).
        if drogue_arm_t is None and v_new < 0 and v >= 0 and t > burnout_t:
            drogue_arm_t = t + rocket.apogee_drogue_delay_s
        if not drogue_deployed and drogue_arm_t is not None and t >= drogue_arm_t:
            drogue_deployed = True

        # Main deploy on altitude crossing during descent.
        if drogue_deployed and not main_deployed and v_new < 0 \
                and h_new <= rocket.main_deploy_agl_m:
            main_deployed = True
            main_deploy_t = t

        # Burnout snapshot.
        if abs(t - motor.burn_time_s) < dt:
            burnout_alt = h
            burnout_v = v

        # Landing: altitude crosses zero on the way down.
        if h_new <= 0.0 and v_new < 0:
            h_new = 0.0
            landing_t = t
            landing_v = v
            t_arr[i] = t
            h_arr[i] = h_new
            v_arr[i] = v_new
            a_arr[i] = a
            F_arr[i] = F_thrust
            m_arr[i] = m
            M_arr[i] = v_abs / a_sound if a_sound > 0 else 0.0
            state.append("LANDED")
            i += 1
            break

        # Annotate phase
        if t < motor.burn_time_s:
            phase = "BOOST" if not on_rail else "RAIL"
        elif not drogue_deployed:
            phase = "COAST"
        elif not main_deployed:
            phase = "DROGUE_DESCENT"
        else:
            phase = "MAIN_DESCENT"

        t_arr[i] = t
        h_arr[i] = h
        v_arr[i] = v
        a_arr[i] = a
        F_arr[i] = F_thrust
        m_arr[i] = m
        M_arr[i] = v_abs / a_sound if a_sound > 0 else 0.0
        state.append(phase)

        h, v = h_new, v_new
        t += dt
        i += 1

        if progress_cb is not None and (i % 1000) == 0:
            progress_cb(t, h)

    # Trim
    t_arr = t_arr[:i]
    h_arr = h_arr[:i]
    v_arr = v_arr[:i]
    a_arr = a_arr[:i]
    F_arr = F_arr[:i]
    m_arr = m_arr[:i]
    M_arr = M_arr[:i]

    max_v_idx = int(np.argmax(v_arr))
    max_a_idx = int(np.argmax(a_arr))

    return FlightResult(
        t=t_arr,
        altitude=h_arr,
        velocity=v_arr,
        acceleration=a_arr,
        thrust=F_arr,
        mass=m_arr,
        mach=M_arr,
        state=state,
        motor=motor.designation,
        rocket_name=rocket.name,
        apogee_m=apogee_h,
        apogee_t=apogee_t,
        max_velocity_ms=float(v_arr[max_v_idx]),
        max_velocity_t=float(t_arr[max_v_idx]),
        max_accel_g=float(a_arr[max_a_idx] / G0),
        max_mach=float(np.max(M_arr)),
        burnout_t=motor.burn_time_s,
        burnout_alt=float(burnout_alt),
        burnout_v=float(burnout_v),
        main_deploy_t=main_deploy_t,
        landing_t=landing_t,
        landing_v=landing_v,
        rail_exit_v=float(rail_exit_v),
    )


# -----------------------------------------------------------------------------
# Reporting
# -----------------------------------------------------------------------------
def print_summary(r: FlightResult) -> None:
    print(f"\n=== {r.rocket_name} on {r.motor} ===")
    print(f"  rail exit velocity:  {r.rail_exit_v:>7.1f} m/s "
          f"({'OK' if r.rail_exit_v >= 15 else 'LOW (need >=15 m/s for stability)'})")
    print(f"  burnout:             t={r.burnout_t:>5.2f} s  "
          f"alt={r.burnout_alt:>6.1f} m  v={r.burnout_v:>6.1f} m/s")
    print(f"  apogee:              t={r.apogee_t:>5.2f} s  "
          f"alt={r.apogee_m:>7.1f} m  ({r.apogee_m * 3.281:>6.1f} ft)")
    print(f"  max velocity:        {r.max_velocity_ms:>7.1f} m/s "
          f"(Mach {r.max_mach:.2f})")
    print(f"  max acceleration:    {r.max_accel_g:>7.2f} g")
    if r.main_deploy_t is not None:
        print(f"  main deployed:       t={r.main_deploy_t:>5.2f} s")
    if r.landing_t is not None:
        print(f"  landing:             t={r.landing_t:>5.2f} s  "
              f"v={r.landing_v:>5.1f} m/s")
    else:
        print("  landing:             not reached within sim time")


def run_drag_comparison(
    motor_name: str = DRAG_COMPARE_MOTOR,
    *,
    launch_alt_msl_m: float = 0.0,
    dt: float = 0.005,
) -> List[Tuple[RocketConfig, FlightResult]]:
    """Run all DRAG_CONFIGS on the given motor and print a comparison table.
    Returns the (config, result) pairs so callers can plot or post-process."""
    motor = get_motor(motor_name)
    runs: List[Tuple[RocketConfig, FlightResult]] = []
    for cfg in DRAG_CONFIGS:
        r = simulate(cfg, motor, launch_alt_msl_m=launch_alt_msl_m, dt=dt)
        runs.append((cfg, r))

    baseline_apogee = runs[0][1].apogee_m

    print(f"\n=== Drag reduction comparison on {motor_name} ===")
    print(f"  {'config':<10} {'body':>6} {'Cd':>6} {'fins':>5} "
          f"{'dry':>7} {'apogee':>10} {'vmax':>9} {'vs Stock':>14}")
    print("  " + "-" * 78)
    for cfg, r in runs:
        delta = r.apogee_m - baseline_apogee
        delta_str = "--" if cfg is runs[0][0] else f"{delta:+.0f} m ({delta / baseline_apogee * 100:+.1f}%)"
        print(f"  {cfg.name:<10} "
              f"{cfg.diameter_m * 1000:>4.0f}mm "
              f"{cfg.cd:>6.2f} "
              f"{cfg.num_fins:>5d} "
              f"{cfg.dry_mass_kg * 1000:>5.0f}g "
              f"{r.apogee_m:>8.0f} m "
              f"{r.max_velocity_ms:>6.1f} m/s "
              f"{delta_str:>14}")
    return runs


def plot_drag_compare(
    runs: List[Tuple[RocketConfig, FlightResult]],
    save_path: Optional[str] = None,
) -> None:
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for cfg, r in runs:
        label = f"{cfg.name} (Cd={cfg.cd:.2f}) -> {r.apogee_m:.0f} m"
        axes[0].plot(r.t, r.altitude, label=label)
        axes[1].plot(r.t, r.velocity, label=cfg.name)
    axes[0].set_ylabel("altitude (m AGL)")
    axes[0].set_title(f"Drag reduction comparison — {runs[0][1].motor}")
    axes[0].legend()
    axes[1].set_ylabel("velocity (m/s)")
    axes[1].set_xlabel("time (s)")
    axes[1].axhline(0, color="#888", linewidth=0.5)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=120)
        print(f"saved plot to {save_path}")
    else:
        plt.show()


def plot_result(r: FlightResult, save_path: Optional[str] = None) -> None:
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(4, 1, figsize=(10, 11), sharex=True)
    axes[0].plot(r.t, r.altitude, color="#3a86ff")
    axes[0].set_ylabel("altitude (m AGL)")
    axes[0].set_title(f"{r.rocket_name} on {r.motor} — apogee {r.apogee_m:.0f} m")
    axes[0].axvline(r.burnout_t, color="#888", linestyle="--", linewidth=0.5)
    axes[0].axvline(r.apogee_t,  color="#888", linestyle="--", linewidth=0.5)

    axes[1].plot(r.t, r.velocity, color="#fb5607")
    axes[1].axhline(0, color="#888", linewidth=0.5)
    axes[1].set_ylabel("velocity (m/s)")

    axes[2].plot(r.t, r.acceleration / G0, color="#8338ec")
    axes[2].axhline(0, color="#888", linewidth=0.5)
    axes[2].set_ylabel("accel (g)")

    axes[3].plot(r.t, r.thrust, color="#2a9d8f")
    axes[3].set_ylabel("thrust (N)")
    axes[3].set_xlabel("time (s)")

    for ax in axes:
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=120)
        print(f"saved plot to {save_path}")
    else:
        plt.show()


def plot_compare(results: List[FlightResult], save_path: Optional[str] = None) -> None:
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for r in results:
        axes[0].plot(r.t, r.altitude, label=f"{r.motor} -> {r.apogee_m:.0f} m")
        axes[1].plot(r.t, r.velocity, label=r.motor)
    axes[0].set_ylabel("altitude (m AGL)")
    axes[0].set_title("Motor comparison")
    axes[0].legend()
    axes[1].set_ylabel("velocity (m/s)")
    axes[1].set_xlabel("time (s)")
    axes[1].axhline(0, color="#888", linewidth=0.5)
    for ax in axes:
        ax.grid(True, alpha=0.3)
    plt.tight_layout()
    if save_path:
        plt.savefig(save_path, dpi=120)
        print(f"saved plot to {save_path}")
    else:
        plt.show()


# -----------------------------------------------------------------------------
# CLI
# -----------------------------------------------------------------------------
def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Starshot 1D flight simulator")
    p.add_argument("--motor", default=None,
                   help=f"motor designation. Known: {', '.join(list_motors())}")
    p.add_argument("--mass", type=float, default=DEFAULT_ROCKET.dry_mass_kg,
                   help="rocket dry mass (kg)")
    p.add_argument("--cd", type=float, default=DEFAULT_ROCKET.cd,
                   help="drag coefficient")
    p.add_argument("--diameter", type=float, default=DEFAULT_ROCKET.diameter_m,
                   help="body diameter (m)")
    p.add_argument("--main-alt", type=float,
                   default=DEFAULT_ROCKET.main_deploy_agl_m,
                   help="main chute deploy altitude (m AGL)")
    p.add_argument("--launch-alt", type=float, default=0.0,
                   help="launch site altitude MSL (m)")
    p.add_argument("--dt", type=float, default=0.005,
                   help="simulation timestep (s)")
    p.add_argument("--save", type=str, default=None,
                   help="save plot to PNG instead of showing")
    p.add_argument("--compare", nargs="+", default=None,
                   help="motor designations to compare side-by-side")
    p.add_argument("--compare-drag", action="store_true",
                   help="compare drag-reduction configs (Stock/Smoothed/"
                        "Optimized/Race) on the I284W motor")
    p.add_argument("--quiet", action="store_true",
                   help="don't open the plot window")
    return p.parse_args()


def main() -> None:
    args = _parse_args()

    if args.compare_drag:
        runs = run_drag_comparison(
            launch_alt_msl_m=args.launch_alt, dt=args.dt)
        if not args.quiet:
            plot_drag_compare(runs, args.save)
        return

    rocket = RocketConfig(
        dry_mass_kg=args.mass,
        diameter_m=args.diameter,
        cd=args.cd,
        cd_drogue=DEFAULT_ROCKET.cd_drogue,
        drogue_area_m2=DEFAULT_ROCKET.drogue_area_m2,
        cd_main=DEFAULT_ROCKET.cd_main,
        main_area_m2=DEFAULT_ROCKET.main_area_m2,
        main_deploy_agl_m=args.main_alt,
        name=DEFAULT_ROCKET.name,
    )

    # No motor specified at all -> default to comparing the full motor lineup.
    compare_list = args.compare
    if compare_list is None and args.motor is None:
        compare_list = list(DEFAULT_COMPARE_MOTORS)

    if compare_list:
        results = []
        for name in compare_list:
            motor = get_motor(name)
            r = simulate(rocket, motor,
                         launch_alt_msl_m=args.launch_alt, dt=args.dt)
            print_summary(r)
            results.append(r)
        if not args.quiet:
            plot_compare(results, args.save)
        return

    motor = get_motor(args.motor)
    r = simulate(rocket, motor,
                 launch_alt_msl_m=args.launch_alt, dt=args.dt)
    print_summary(r)
    if not args.quiet:
        plot_result(r, args.save)


if __name__ == "__main__":
    main()
