"""Guided pursuer entity."""

from controllers.base import Sensor
from controllers.rk4 import step as rk4_step
from entities.base import EntityResult, EntityState, frozen_mapping


class PursuerEntity:
    """Owns pursuer vehicle limits and delegates aim selection to its guidance."""

    def __init__(self, config, controller):
        self.config = config
        self.controller = controller

    def step(self, context):
        state = context.world_snapshot["pursuer"]
        observation = context.external_inputs.get("observation_frame")
        track = (observation.closest_track(state.position_m, "foe")
                 if observation else None)
        if track is None:
            return EntityResult(
                EntityState("pursuer", "pursuer", state.position_m, state.velocity_m_s),
                frozen_mapping({"controller": "no_track", "aim_point_m": None}))
        sensor = Sensor(
            state.position_m, state.velocity_m_s,
            track.position_m, track.velocity_m_s,
            self.config.speed_m_s, self.config.max_accel_m_s2,
            self.config.max_slowdown_m_s2, context.dt_s)
        aim_point = self.controller.aim_point(sensor)
        command = self.controller.command_for(sensor)
        position, velocity = rk4_step(
            state.position_m, state.velocity_m_s,
            command.acceleration_m_s2, context.dt_s)
        return EntityResult(
            EntityState("pursuer", "pursuer", position, velocity),
            frozen_mapping({"controller": command.source,
                            "acceleration_m_s2": command.acceleration_m_s2,
                            "aim_point_m": aim_point}))
