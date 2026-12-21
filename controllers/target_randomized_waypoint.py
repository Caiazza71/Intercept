"""Deterministic randomized waypoint mission generation for target entities."""
import random

from controllers.target_waypoint import WaypointTargetController

class RandomizedWaypointTargetController(WaypointTargetController):
    def mission_points(self, config):
        randomizer = random.Random(config.random_waypoint_seed)
        start, final = config.position_m, config.final_target_m
        points = []
        for index in range(1, config.random_waypoint_count + 1):
            fraction = index / (config.random_waypoint_count + 1)
            center = tuple(a + (b - a) * fraction for a, b in zip(start, final))
            spread = config.random_waypoint_spread_m
            point = tuple(value + randomizer.uniform(-spread, spread) for value in center)
            points.append((point[0], point[1], max(0.0, point[2])))
        return tuple(points) + (final,)
