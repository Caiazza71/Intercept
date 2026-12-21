import unittest

from controllers import create_target_controller
from entities.base import EntityState, StepContext, frozen_mapping
from entities.target import TargetEntity
from simhost.model import TargetConfig


class TargetEntityTests(unittest.TestCase):
    def test_top_down_controller_climbs_then_dives_inside_horizontal_range(self):
        config = TargetConfig(
            (1000, 0, 100), 100, (), (0, 0, 0), 10,
            controller_name="top-down",
            flight_pathing={
                "climb_altitude_m": 500,
                "max_climb_rate_m_s": 40,
                "dive_horizontal_range_m": 200,
                "altitude_tolerance_m": 10,
            })
        controller = create_target_controller("top-down")
        points = controller.mission_points(config)
        climbing = EntityState("target", "target", (1000, 0, 100), (0, 0, 0),
                               frozen_mapping({"waypoint_index": 0}))
        diving = EntityState("target", "target", (100, 0, 500), (0, 0, 0),
                             frozen_mapping({"waypoint_index": 0}))
        low_diving = EntityState("target", "target", (100, 0, 100), (0, 0, 0),
                                 frozen_mapping({"waypoint_index": 0}))
        level = EntityState("target", "target", (1000, 0, 500), (0, 0, 0),
                            frozen_mapping({"waypoint_index": 0}))
        context = StepContext(0, 0.0, .1, (0, 0, 0), frozen_mapping({}))
        climb_command = controller.command_for(climbing, context, config, points)
        self.assertEqual(climb_command.source, "top-down-climb")
        self.assertLess(climb_command.acceleration_m_s2[0], 0.0)
        self.assertGreater(climb_command.acceleration_m_s2[2], 0.0)
        self.assertEqual(
            controller.command_for(level, context, config, points).source,
            "top-down-level")
        self.assertEqual(
            controller.command_for(diving, context, config, points).source,
            "top-down-dive")
        self.assertEqual(
            controller.command_for(low_diving, context, config, points).source,
            "top-down-dive")

    def test_randomized_waypoint_mission_is_seeded_and_ends_at_final_target(self):
        config = TargetConfig(
            (0, 0, 100), 20, (), (600, 300, 0), 10,
            controller_name="randomized-waypoint",
            random_waypoint_count=2, random_waypoint_spread_m=50,
            random_waypoint_seed=7)
        controller = create_target_controller(config.controller_name)
        self.assertEqual(controller.mission_points(config), controller.mission_points(config))
        self.assertEqual(controller.mission_points(config)[-1], config.final_target_m)

    def test_waypoint_progression_is_reported_as_an_event(self):
        entity = TargetEntity(TargetConfig(
            (0, 0, 0), 10, ((0, 0, 0),), (100, 0, 0), 1))
        context = StepContext(
            0, 0.0, .1, (0, 0, 0),
            frozen_mapping({"target": EntityState(
                "target", "target", (0, 0, 0), (0, 0, 0),
                frozen_mapping({"waypoint_index": 0}))}))
        result = entity.step(context)
        self.assertEqual(result.diagnostics["controller"], "waypoint")
        self.assertEqual(result.next_state.attributes["waypoint_index"], 1)
        self.assertEqual(result.events[0].kind, "waypoint_reached")


if __name__ == "__main__":
    unittest.main()
