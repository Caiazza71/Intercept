"""Constant-velocity intercept controller with RK4 target prediction."""
import math

from controllers.direct_pursuit import _guidance_command, _magnitude, _scale, _subtract


class Rk4InterceptController:
    def command_for(self, sensor):
        relative = _subtract(sensor.target_position_m, sensor.pursuer_position_m)
        target_speed_squared = sum(value * value for value in sensor.target_velocity_m_s)
        a = target_speed_squared - sensor.pursuer_cruise_speed_m_s ** 2
        b = 2.0 * sum(a_value * b_value
                      for a_value, b_value in zip(relative, sensor.target_velocity_m_s))
        c = sum(value * value for value in relative)
        candidates = []
        if abs(a) > 1e-9:
            discriminant = b * b - 4.0 * a * c
            if discriminant >= 0.0:
                root = math.sqrt(discriminant)
                candidates.extend(((-b - root) / (2.0 * a), (-b + root) / (2.0 * a)))
        elif abs(b) > 1e-9:
            candidates.append(-c / b)
        times = [time_s for time_s in candidates if 0.0 <= time_s <= 60.0]
        time_s = min(times) if times else min(_magnitude(relative) /
                                               max(sensor.pursuer_cruise_speed_m_s, 1e-9), 60.0)
        predicted_target = tuple(position + velocity * time_s
                                 for position, velocity in zip(sensor.target_position_m,
                                                               sensor.target_velocity_m_s))
        return _guidance_command(sensor, predicted_target, "rk4")
