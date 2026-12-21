"""Shared ground-clearance approach geometry for target and pursuer controllers."""
import math

def desired_velocity(position_m, destination_m, speed_m_s, profile, dt_s):
    """Fly horizontally toward the destination while rate-limiting altitude changes."""
    ground_m = profile.get("ground_altitude_m", 0.0)
    cruise_altitude_m = ground_m + profile["cruise_height_m"]
    descent_range_m = profile["descent_start_range_m"]
    horizontal_distance = math.hypot(
        destination_m[0] - position_m[0], destination_m[1] - position_m[1])
    desired_altitude = (destination_m[2] if horizontal_distance <= descent_range_m
                        else cruise_altitude_m)
    max_vertical_speed = min(profile["max_altitude_change_rate_m_s"], speed_m_s)
    altitude_error = desired_altitude - position_m[2]
    # Taper the vertical request near the requested level.  The max rate still
    # applies when far away, while proportional hold avoids altitude hunting.
    vertical_speed = max(
        -max_vertical_speed,
        min(max_vertical_speed,
            altitude_error * profile["altitude_hold_gain_s_inv"]))
    horizontal_speed = math.sqrt(max(speed_m_s ** 2 - vertical_speed ** 2, 0.0))
    direction = ((destination_m[0] - position_m[0]) / horizontal_distance,
                 (destination_m[1] - position_m[1]) / horizontal_distance
                 ) if horizontal_distance else (0.0, 0.0)
    return (direction[0] * horizontal_speed, direction[1] * horizontal_speed,
            vertical_speed)
