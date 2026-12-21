"""Direct line-of-sight pursuit controller."""
from controllers.base import guidance_command

class DirectPursuitController:
    def aim_point(self, sensor):
        return sensor.target_position_m

    def command_for(self, sensor):
        return guidance_command(sensor, self.aim_point(sensor), "direct")
