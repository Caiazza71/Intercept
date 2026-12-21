"""Direct line-of-sight pursuit controller."""
import math

from controllers.base import Command


def _subtract(first, second):
    return tuple(a - b for a, b in zip(first, second))


def _scale(vector, factor):
    return tuple(value * factor for value in vector)


def _magnitude(vector):
    return math.sqrt(sum(value * value for value in vector))


def _guidance_command(sensor, destination, source):
    direction = _subtract(destination, sensor.pursuer_position_m)
    length = _magnitude(direction)
    if not length:
        return Command((0.0, 0.0, 0.0), source)
    desired_velocity = _scale(direction, sensor.pursuer_cruise_speed_m_s / length)
    velocity_error = _subtract(desired_velocity, sensor.pursuer_velocity_m_s)
    error_size = _magnitude(velocity_error)
    current_speed = _magnitude(sensor.pursuer_velocity_m_s)
    limit = (sensor.max_accel_m_s2 if sensor.pursuer_cruise_speed_m_s >= current_speed
             else sensor.max_slowdown_m_s2)
    if error_size:
        velocity_error = _scale(velocity_error, min(1.0, limit * sensor.dt_s / error_size))
    return Command(_scale(velocity_error, 1.0 / sensor.dt_s), source)


class DirectPursuitController:
    def command_for(self, sensor):
        return _guidance_command(sensor, sensor.target_position_m, "direct")
