"""Target controller using the shared ground-clearance approach profile."""
from controllers.base import target_velocity_command
from controllers.ground_follow import desired_velocity


class GroundFollowTargetController:
    show_mission_route = False

    def mission_points(self, config):
        return (config.final_target_m,)

    def command_for(self, state, context, config, points):
        velocity = desired_velocity(
            state.position_m, config.final_target_m, config.speed_m_s,
            config.flight_pathing, context.dt_s)
        return target_velocity_command(
            state, context, config, velocity, config.final_target_m, 0,
            "ground-follow")
