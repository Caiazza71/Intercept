import unittest

from simhost.model import PursuerConfig, Scenario, TargetConfig
from simhost.world import World


class WorldTests(unittest.TestCase):
    def test_terminal_conditions_are_exposed_as_world_events(self):
        scenario = Scenario(
            "test", .1, 5, 4,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((3, 0, 0), 0, (), (3, 0, 0), .1))
        world = World(scenario)
        world.step()
        self.assertEqual(world.state.status, "intercepted")
        self.assertEqual(world.last_events[-1].kind, "intercepted")


if __name__ == "__main__":
    unittest.main()
