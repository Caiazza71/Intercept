"""Target guidance that climbs in, levels in, then begins a terminal dive."""
import math

from controllers.base import target_guidance_command, target_velocity_command


class TopDownTargetController:
    show_mission_route = False

    def altitude_plane_m(self, config):
        return config.flight_pathing["climb_altitude_m"]

    def mission_points(self, config):
        climb_altitude = config.flight_pathing["climb_altitude_m"]
        climb_point = (config.position_m[0], config.position_m[1], climb_altitude)
        return climb_point, config.final_target_m

    def command_for(self, state, context, config, points):
        settings = config.flight_pathing
        final_target = config.final_target_m
        delta_x = final_target[0] - state.position_m[0]
        delta_y = final_target[1] - state.position_m[1]
        horizontal_distance = math.hypot(delta_x, delta_y)
        horizontal_direction = ((delta_x / horizontal_distance, delta_y / horizontal_distance)
                                if horizontal_distance else (0.0, 0.0))
        altitude_ready = state.position_m[2] >= (
            settings["climb_altitude_m"] - settings["altitude_tolerance_m"])
        # Terminal geometry is authoritative. Once the target enters the x/y
        # dive radius, do not return to climb/level guidance if altitude varies.
        if horizontal_distance <= settings["dive_horizontal_range_m"]:
            return target_guidance_command(
                state, context, config, final_target, 1, "top-down-dive")
        if altitude_ready:
            desired_velocity = (
                horizontal_direction[0] * config.speed_m_s,
                horizontal_direction[1] * config.speed_m_s,
                0.0,
            )
            return target_velocity_command(
                state, context, config, desired_velocity, final_target, 0,
                "top-down-level")
        climb_rate = min(settings["max_climb_rate_m_s"], config.speed_m_s)
        horizontal_speed = math.sqrt(max(config.speed_m_s ** 2 - climb_rate ** 2, 0.0))
        desired_velocity = (
            horizontal_direction[0] * horizontal_speed,
            horizontal_direction[1] * horizontal_speed,
            climb_rate,
        )
        return target_velocity_command(
            state, context, config, desired_velocity, points[0], 0,
            "top-down-climb")
