import json
import tempfile
import unittest

from simhost.model import PursuerConfig, Scenario, TargetConfig
from simhost.replay import load_state_records
from simhost.telemetry import TelemetryWriter
from simhost.world import World


class ReplayTests(unittest.TestCase):
    def test_metadata_records_resolved_scenario_seed(self):
        scenario = Scenario(
            "test", .1, 1, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((30, 0, 0), 5, (), (0, 0, 0), .1),
            seed=123)
        with tempfile.TemporaryDirectory() as directory:
            telemetry = TelemetryWriter(directory, scenario)
            telemetry.close()
            with open(telemetry.metadata_path) as handle:
                self.assertEqual(json.load(handle)["seed"], 123)

    def test_csv_replay_matches_authoritative_world_frames(self):
        scenario = Scenario(
            "test", .1, 1, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((30, 0, 0), 5, (), (0, 0, 0), .1))
        with tempfile.TemporaryDirectory() as directory:
            world = World(scenario)
            telemetry = TelemetryWriter(directory, scenario)
            expected = [world.state_record()]
            telemetry.write(world.state)
            for _ in range(3):
                world.step()
                telemetry.write(world.state)
                expected.append(world.state_record())
            telemetry.close()
            records = load_state_records(telemetry.csv_path)
        self.assertEqual(records, expected)


if __name__ == "__main__":
    unittest.main()
