"""Sensor and command records shared by pluggable 3D controllers."""
from dataclasses import dataclass
import math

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

@dataclass
class TargetCommand:
    acceleration_m_s2: tuple
    waypoint_index: int
    destination_m: tuple
    source: str

def add(first, second):
    return tuple(a + b for a, b in zip(first, second))

def subtract(first, second):
    return tuple(a - b for a, b in zip(first, second))

def scale(vector, factor):
    return tuple(value * factor for value in vector)

def magnitude(vector):
    return math.sqrt(sum(value * value for value in vector))

def normalize(vector):
    length = distance(vector, (0.0, 0.0, 0.0))
    return scale(vector, 1.0 / length) if length else (0.0, 0.0, 0.0)

def distance(first, second):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first, second)))

def guidance_command(sensor, destination, source):
    direction = subtract(destination, sensor.pursuer_position_m)
    length = magnitude(direction)
    if not length:
        return Command((0.0, 0.0, 0.0), source)
    desired_velocity = scale(direction, sensor.pursuer_cruise_speed_m_s / length)
    velocity_error = subtract(desired_velocity, sensor.pursuer_velocity_m_s)
    error_size = magnitude(velocity_error)
    current_speed = magnitude(sensor.pursuer_velocity_m_s)
    limit = (sensor.max_accel_m_s2 if sensor.pursuer_cruise_speed_m_s >= current_speed
             else sensor.max_slowdown_m_s2)
    if error_size:
        velocity_error = scale(velocity_error, min(1.0, limit * sensor.dt_s / error_size))
    return Command(scale(velocity_error, 1.0 / sensor.dt_s), source)


def target_guidance_command(state, context, config, destination, waypoint_index, source):
    """Turn a target destination into a bounded acceleration command."""
    desired_velocity = scale(
        normalize(subtract(destination, state.position_m)), config.speed_m_s)
    return target_velocity_command(
        state, context, config, desired_velocity, destination, waypoint_index, source)


def target_velocity_command(state, context, config, desired_velocity, destination,
                            waypoint_index, source):
    """Turn a desired target velocity into a bounded acceleration command."""
    velocity_error = subtract(desired_velocity, state.velocity_m_s)
    error_size = magnitude(velocity_error)
    current_speed = magnitude(state.velocity_m_s)
    limit = (config.max_accel_m_s2 if config.speed_m_s >= current_speed
             else config.max_slowdown_m_s2)
    if error_size:
        velocity_error = scale(
            velocity_error, min(1.0, limit * context.dt_s / error_size))
    return TargetCommand(scale(velocity_error, 1.0 / context.dt_s),
                         waypoint_index, destination, source)
