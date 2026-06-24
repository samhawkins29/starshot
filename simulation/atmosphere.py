"""
ISA standard atmosphere model.

Implements the International Standard Atmosphere up through the stratopause.
For our model rocket use case (< 3 km), the troposphere model is plenty.
Returned values:
  - temperature (K)
  - pressure (Pa)
  - density (kg / m^3)
  - speed of sound (m/s)
"""

from __future__ import annotations

import math
from dataclasses import dataclass


# Sea-level reference values (ISA)
T0 = 288.15          # K
P0 = 101325.0        # Pa
RHO0 = 1.225         # kg / m^3
G0 = 9.80665         # m / s^2
R = 287.05287        # J / (kg K)  -- specific gas constant for dry air
GAMMA = 1.4          # ratio of specific heats

# Tropospheric lapse rate
LAPSE_TROPO = 0.0065   # K / m


@dataclass
class AtmoState:
    altitude_m: float
    temperature_k: float
    pressure_pa: float
    density_kg_m3: float
    speed_of_sound_ms: float


def isa(h: float) -> AtmoState:
    """ISA at altitude h (meters above mean sea level).

    Implemented for the troposphere (h < 11000 m), tropopause through 20 km
    (isothermal at 216.65 K), and the lower stratosphere (20-32 km, lapse
    +1 K / km). Above that we extrapolate the 20-32 km layer because we
    won't fly anywhere near it.
    """
    if h < 11000.0:
        T = T0 - LAPSE_TROPO * h
        P = P0 * (T / T0) ** (G0 / (R * LAPSE_TROPO))
    elif h < 20000.0:
        T11 = T0 - LAPSE_TROPO * 11000.0
        P11 = P0 * (T11 / T0) ** (G0 / (R * LAPSE_TROPO))
        T = T11
        P = P11 * math.exp(-G0 * (h - 11000.0) / (R * T11))
    else:
        T11 = T0 - LAPSE_TROPO * 11000.0
        P11 = P0 * (T11 / T0) ** (G0 / (R * LAPSE_TROPO))
        P20 = P11 * math.exp(-G0 * 9000.0 / (R * T11))
        lapse = -0.001  # K / m (T increases with altitude here)
        T = T11 + lapse * (h - 20000.0)
        P = P20 * (T / T11) ** (G0 / (R * lapse))

    rho = P / (R * T)
    a = math.sqrt(GAMMA * R * T)
    return AtmoState(
        altitude_m=h,
        temperature_k=T,
        pressure_pa=P,
        density_kg_m3=rho,
        speed_of_sound_ms=a,
    )


def density(h: float) -> float:
    return isa(h).density_kg_m3


def pressure(h: float) -> float:
    return isa(h).pressure_pa


def speed_of_sound(h: float) -> float:
    return isa(h).speed_of_sound_ms


if __name__ == "__main__":
    for h in (0, 500, 1000, 2000, 3000, 5000, 10000):
        s = isa(h)
        print(f"h={h:>5} m  T={s.temperature_k:6.1f} K  "
              f"P={s.pressure_pa:>8.0f} Pa  rho={s.density_kg_m3:.4f} kg/m^3  "
              f"a={s.speed_of_sound_ms:5.1f} m/s")
