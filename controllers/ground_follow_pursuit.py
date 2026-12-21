"""Pursuit controller that follows the shared ground-clearance profile."""
from controllers.base import guidance_command
from controllers.ground_follow import desired_velocity
from controllers.rk4_intercept import Rk4InterceptController


class GroundFollowPursuitController(Rk4InterceptController):
    def __init__(self, parameters):
        self.profile = parameters["flight_pathing"]

    def command_for(self, sensor):
        aim = self.aim_point(sensor)
        velocity = desired_velocity(
            sensor.pursuer_position_m, aim, sensor.pursuer_cruise_speed_m_s,
            self.profile, sensor.dt_s)
        # guidance_command owns acceleration limiting; provide a point one second ahead.
        shaped_aim = tuple(position + component
                           for position, component in zip(sensor.pursuer_position_m, velocity))
        return guidance_command(sensor, shaped_aim, "ground-follow")
