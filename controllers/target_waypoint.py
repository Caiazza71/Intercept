"""Default waypoint-following guidance for target entities."""
from controllers.base import distance, target_guidance_command

class WaypointTargetController:
    def mission_points(self, config):
        """Return the preset mission route, including the final target."""
        return config.waypoints + (config.final_target_m,)

    def command_for(self, state, context, config, points):
        index = state.attributes.get("waypoint_index", 0)
        while (index < len(points) - 1 and
               distance(state.position_m, points[index]) <= config.waypoint_radius_m):
            index += 1
        destination = points[index]
        return target_guidance_command(state, context, config, destination, index,
                                       "waypoint")
