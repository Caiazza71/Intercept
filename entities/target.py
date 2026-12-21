"""Waypoint-following target entity."""

from controllers import create_target_controller
from controllers.rk4 import step as rk4_step
from entities.base import EntityResult, EntityState, WorldEvent, frozen_mapping


class TargetEntity:
    """Owns the target route, acceleration limits, and waypoint progression."""

    def __init__(self, config):
        self.config = config
        self.controller = create_target_controller(config.controller_name)
        self.points = self.controller.mission_points(config)
        self.show_mission_route = getattr(self.controller, "show_mission_route", True)
        altitude_plane = getattr(self.controller, "altitude_plane_m", None)
        self.altitude_plane_m = altitude_plane(config) if altitude_plane else None

    def step(self, context):
        state = context.world_snapshot["target"]
        position, velocity = state.position_m, state.velocity_m_s
        previous_index = state.attributes.get("waypoint_index", 0)
        command = self.controller.command_for(state, context, self.config, self.points)
        index = command.waypoint_index
        events = []
        while previous_index < index:
            previous_index += 1
            events.append(WorldEvent("waypoint_reached", ("target",),
                                     frozen_mapping({"waypoint_index": previous_index})))
        next_position, next_velocity = rk4_step(
            position, velocity, command.acceleration_m_s2, context.dt_s)
        return EntityResult(
            EntityState("target", "target", next_position, next_velocity,
                        frozen_mapping({"waypoint_index": index})),
            frozen_mapping({"controller": command.source,
                            "destination_m": command.destination_m,
                            "acceleration_m_s2": command.acceleration_m_s2}),
            tuple(events))
