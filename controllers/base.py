"""Sensor and command records shared by pluggable 3D controllers."""
from dataclasses import dataclass


@dataclass
class Sensor:
    pursuer_position_m: tuple
    pursuer_velocity_m_s: tuple
    target_position_m: tuple
    target_velocity_m_s: tuple
    pursuer_cruise_speed_m_s: float
    max_accel_m_s2: float
    max_slowdown_m_s2: float
    dt_s: float


@dataclass
class Command:
    acceleration_m_s2: tuple
    source: str
