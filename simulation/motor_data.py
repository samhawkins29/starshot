"""
Aerotech motor thrust curve data for the Starshot simulation.

Data is sampled from manufacturer published RASP (.eng) files. Each motor has:
  - designation (e.g. "H128W-14A")
  - total impulse (Ns)
  - propellant mass (kg)
  - total mass (kg, motor wet)
  - thrust curve as list of (time_s, thrust_N) pairs

The simulator linearly interpolates between thrust samples and assumes a
constant linear propellant burn (mass(t) = m_propellant * (1 - t / burn_time)).
This is a small approximation -- real motors have a slightly non-linear mass
flow rate -- but for a 1D apogee prediction it is well within the noise of
drag coefficient uncertainty.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass(frozen=True)
class MotorData:
    designation: str
    total_impulse_ns: float
    propellant_mass_kg: float
    total_mass_kg: float          # wet mass (propellant + casing)
    thrust_curve: Tuple[Tuple[float, float], ...]
    diameter_mm: float = 29.0

    @property
    def burn_time_s(self) -> float:
        return self.thrust_curve[-1][0]

    @property
    def empty_mass_kg(self) -> float:
        return self.total_mass_kg - self.propellant_mass_kg

    @property
    def avg_thrust_n(self) -> float:
        return self.total_impulse_ns / self.burn_time_s

    def thrust(self, t: float) -> float:
        """Linearly interpolate thrust at time t (s)."""
        if t <= 0.0:
            return 0.0
        curve = self.thrust_curve
        if t >= curve[-1][0]:
            return 0.0
        # Binary search would be faster, but the curves have ~30 points.
        for i in range(1, len(curve)):
            t1, f1 = curve[i]
            if t1 >= t:
                t0, f0 = curve[i - 1]
                if t1 == t0:
                    return f1
                u = (t - t0) / (t1 - t0)
                return f0 + u * (f1 - f0)
        return 0.0

    def mass(self, t: float) -> float:
        """Total motor mass at time t (kg). Linear propellant consumption."""
        if t <= 0.0:
            return self.total_mass_kg
        if t >= self.burn_time_s:
            return self.empty_mass_kg
        consumed = self.propellant_mass_kg * (t / self.burn_time_s)
        return self.total_mass_kg - consumed


# -----------------------------------------------------------------------------
# Aerotech H128W (29mm) -- White Lightning propellant, 14s delay variant
# Total impulse 176.4 Ns (NAR cert), avg thrust 128 N, burn ~1.4 s
# Source: Aerotech .eng files; values published in NAR S&T database.
# -----------------------------------------------------------------------------
H128W = MotorData(
    designation="H128W-14A",
    total_impulse_ns=176.4,
    propellant_mass_kg=0.0830,
    total_mass_kg=0.1830,
    diameter_mm=29.0,
    thrust_curve=(
        (0.000,   0.0),
        (0.046, 192.7),
        (0.110, 188.0),
        (0.205, 165.3),
        (0.302, 144.9),
        (0.402, 130.1),
        (0.503, 119.8),
        (0.603, 113.8),
        (0.700, 110.4),
        (0.802, 107.4),
        (0.901, 104.5),
        (1.000, 100.7),
        (1.101,  94.6),
        (1.205,  86.3),
        (1.305,  72.5),
        (1.402,  41.4),
        (1.500,   0.0),
    ),
)


# -----------------------------------------------------------------------------
# Aerotech H180W (29mm) -- White Lightning, 10s delay variant
# Total impulse 200 Ns (rounded), avg thrust 180 N, burn ~1.1 s
# -----------------------------------------------------------------------------
H180W = MotorData(
    designation="H180W-10A",
    total_impulse_ns=200.0,
    propellant_mass_kg=0.0980,
    total_mass_kg=0.2010,
    diameter_mm=29.0,
    thrust_curve=(
        (0.000,   0.0),
        (0.040, 245.0),
        (0.085, 248.0),
        (0.150, 232.0),
        (0.220, 215.0),
        (0.310, 196.0),
        (0.420, 180.0),
        (0.530, 167.0),
        (0.640, 153.0),
        (0.750, 138.0),
        (0.850, 117.0),
        (0.950,  85.0),
        (1.040,  45.0),
        (1.110,   0.0),
    ),
)


# -----------------------------------------------------------------------------
# Aerotech I200W (38mm) -- Phase 2 motor, 14s delay
# Total impulse 380 Ns, avg thrust 200 N, burn ~1.9 s
# -----------------------------------------------------------------------------
I200W = MotorData(
    designation="I200W-14A",
    total_impulse_ns=380.0,
    propellant_mass_kg=0.1850,
    total_mass_kg=0.3650,
    diameter_mm=38.0,
    thrust_curve=(
        (0.000,   0.0),
        (0.045, 280.0),
        (0.150, 270.0),
        (0.300, 250.0),
        (0.500, 225.0),
        (0.700, 205.0),
        (0.900, 190.0),
        (1.100, 175.0),
        (1.300, 160.0),
        (1.500, 140.0),
        (1.700, 110.0),
        (1.850,  60.0),
        (1.950,   0.0),
    ),
)


# -----------------------------------------------------------------------------
# Aerotech I284W (29mm) -- White Lightning, 14s delay variant
# Total impulse 284 Ns, avg thrust ~178 N, peak ~340 N, burn ~1.6 s.
# Same casing diameter as the H-class motors (29mm) so it's a drop-in upgrade
# for the Phase 1 airframe without re-tubing the motor mount.
# -----------------------------------------------------------------------------
I284W = MotorData(
    designation="I284W-14A",
    total_impulse_ns=284.0,
    propellant_mass_kg=0.1450,
    total_mass_kg=0.2650,
    diameter_mm=29.0,
    thrust_curve=(
        (0.000,   0.0),
        (0.045, 340.0),
        (0.120, 325.0),
        (0.250, 285.0),
        (0.450, 245.0),
        (0.650, 205.0),
        (0.850, 175.0),
        (1.050, 145.0),
        (1.250, 110.0),
        (1.400,  70.0),
        (1.530,  30.0),
        (1.600,   0.0),
    ),
)


CATALOG = {m.designation: m for m in (H128W, H180W, I200W, I284W)}


def list_motors() -> List[str]:
    return sorted(CATALOG.keys())


def get(designation: str) -> MotorData:
    if designation not in CATALOG:
        raise KeyError(
            f"unknown motor '{designation}'. "
            f"known: {', '.join(list_motors())}"
        )
    return CATALOG[designation]


if __name__ == "__main__":
    for name in list_motors():
        m = get(name)
        print(f"{m.designation}: I_t={m.total_impulse_ns:.1f} Ns, "
              f"m_prop={m.propellant_mass_kg*1000:.1f} g, "
              f"m_wet={m.total_mass_kg*1000:.1f} g, "
              f"t_burn={m.burn_time_s:.2f} s, "
              f"F_avg={m.avg_thrust_n:.1f} N")
