import unittest

from simhost import observer_protocol
from simhost.model import PursuerConfig, Scenario, TargetConfig
from simhost.world import World


class ObserverProtocolTests(unittest.TestCase):
    def setUp(self):
        scenario = Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((50, 0, 0), 10, (), (0, 0, 0), .1))
        self.world = World(scenario)

    def test_state_record_is_viewer_neutral_and_versioned(self):
        record = observer_protocol.state(self.world)
        self.assertEqual(record["version"], 1)
        self.assertEqual(record["type"], "STATE")
        self.assertEqual(record["sequence"], 0)
        self.assertEqual(
            [entity["id"] for entity in record["entities"]],
            ["pursuer", "target"])
        self.assertEqual(record["entities"][0]["position_m"], (0, 0, 0))

    def test_mission_record_is_viewer_neutral_and_versioned(self):
        record = observer_protocol.mission(self.world.scenario)
        self.assertEqual(record["version"], 1)
        self.assertEqual(record["type"], "MISSION")
        self.assertEqual(
            [entity["designation"] for entity in record["entities"]],
            ["friendly", "foe"])
        seeker = next(sensor for sensor in record["sensors"]
                      if sensor["type"] == "seeker")
        self.assertEqual(seeker["owner_entity_id"], "pursuer")

    def test_run_record_identifies_completed_telemetry(self):
        record = observer_protocol.run("runs/example.csv")
        self.assertEqual(record["type"], "RUN")
        self.assertEqual(record["telemetry_csv"], "runs/example.csv")


if __name__ == "__main__":
    unittest.main()
