import unittest

from entities.base import EntityResult, EntityState, StepContext, WorldEvent, frozen_mapping
from simhost.model import PursuerConfig, Scenario, Simulation, TargetConfig


class EntityContractTests(unittest.TestCase):
    def test_contract_records_are_immutable(self):
        state = EntityState("pursuer", "pursuer", (0, 0, 0), (1, 0, 0))
        result = EntityResult(state, events=(WorldEvent("example"),))
        self.assertEqual(result.next_state.entity_id, "pursuer")
        with self.assertRaises(TypeError):
            result.diagnostics["mode"] = "changed"

    def test_simulation_exposes_immutable_step_context(self):
        scenario = Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((50, 0, 0), 10, (), (0, 0, 0), .1))
        context = Simulation(scenario).step_context()
        self.assertIsInstance(context, StepContext)
        self.assertEqual(context.world_snapshot["target"].entity_id, "target")
        with self.assertRaises(TypeError):
            context.world_snapshot["new"] = None


if __name__ == "__main__":
    unittest.main()
