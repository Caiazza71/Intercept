import unittest

from simhost.model import (PursuerConfig, Scenario, Simulation, TargetConfig,
                           advance_toward)
from controllers.rk4 import step as rk4_step


class SimulationTests(unittest.TestCase):
    def test_advance_toward_stops_at_destination(self):
        self.assertEqual(advance_toward((0, 0, 0), (1, 0, 0), 100, .1), (1, 0, 0))

    def test_rk4_integrates_constant_acceleration(self):
        position, velocity = rk4_step((0, 0, 0), (10, 0, 0), (2, 0, 0), 3)
        self.assertEqual(position, (39.0, 0.0, 0.0))
        self.assertEqual(velocity, (16.0, 0.0, 0.0))

    def test_pursuer_intercepts_target(self):
        scenario = Scenario(
            "test", .1, 5, 4,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((5, 0, 0), 0, (), (5, 0, 0), .1))
        self.assertEqual(Simulation(scenario).step().status, "intercepted")

    def test_state_record_is_json_ready(self):
        scenario = Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((5, 0, 0), 0, (), (5, 0, 0), .1))
        record = Simulation(scenario).state_record()
        self.assertEqual(record["type"], "STATE")
        self.assertEqual(record["pursuer_position_m"], (0, 0, 0))


if __name__ == "__main__":
    unittest.main()
