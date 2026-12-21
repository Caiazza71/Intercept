import unittest

from entities.base import EntityState, frozen_mapping
from simhost.model import PursuerConfig, Scenario, TargetConfig
from simhost.sensor_network import AttachedRangeSensor, ExternalRangeSensor, SensorNetwork, Track
from simhost.world import World


class SensorNetworkTests(unittest.TestCase):
    def setUp(self):
        self.snapshot = frozen_mapping({
            "pursuer": EntityState("pursuer", "pursuer", (0, 0, 0), (0, 0, 0)),
            "target": EntityState("target", "target", (100, 0, 0), (1, 0, 0)),
        })

    def test_local_sensor_respects_range(self):
        network = SensorNetwork((AttachedRangeSensor("seeker", "pursuer", 50),))
        frame = network.observe(self.snapshot, ("pursuer",), 0.0)["pursuer"]
        self.assertEqual(frame.local_tracks, ())

    def test_local_tracks_precede_external_tracks(self):
        network = SensorNetwork((
            AttachedRangeSensor("seeker", "pursuer", 200),
            ExternalRangeSensor("radar", (0, 0, 0), 200),
        ))
        frame = network.observe(self.snapshot, ("pursuer",), 0.0)["pursuer"]
        self.assertEqual(frame.preferred_track().source_id, "seeker")
        self.assertEqual(frame.external_tracks[0].source_id, "radar")

    def test_external_radar_detects_target_from_ground_origin(self):
        network = SensorNetwork((ExternalRangeSensor("ground-radar", (0, 0, 0), 100),))
        frame = network.observe(self.snapshot, ("pursuer",), 0.0)["pursuer"]
        self.assertEqual(frame.external_tracks[0].source_id, "ground-radar")

    def test_radar_track_is_delivered_after_its_latency(self):
        network = SensorNetwork((
            ExternalRangeSensor("ground-radar", (0, 0, 0), 200, latency_s=.1),))
        self.assertEqual(
            network.observe(self.snapshot, ("pursuer",), 0.0)["pursuer"].external_tracks, ())
        frame = network.observe(self.snapshot, ("pursuer",), .1)["pursuer"]
        self.assertEqual(frame.external_tracks[0].sample_time_s, 0.0)

    def test_pursuer_waits_for_first_delayed_target_track(self):
        scenario = Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20, seeker_range_m=0),
            TargetConfig((100, 0, 0), 0, (), (0, 0, 0), .1))
        network = SensorNetwork((
            ExternalRangeSensor("ground-radar", (0, 0, 0), 200, latency_s=.1),))
        world = World(scenario, sensor_network=network)
        world.step()
        self.assertEqual(world.state.pursuer_position_m, (0.0, 0.0, 0.0))
        world.step()
        self.assertGreater(world.state.pursuer_position_m[0], 0.0)

    def test_seeker_gimbal_uses_external_track_to_acquire_before_local_range(self):
        snapshot = frozen_mapping({
            "pursuer": EntityState("pursuer", "pursuer", (0, 0, 0), (1, 0, 0)),
            "target": EntityState("target", "target", (100, 36.4, 0), (0, 0, 0)),
        })
        sensor = AttachedRangeSensor("seeker", "pursuer", 200, 25, 12.5)
        self.assertFalse(sensor.observe(snapshot, "pursuer", 0.0))
        cue = Track("target", "ground-radar", (100, 36.4, 0), (0, 0, 0))
        self.assertTrue(sensor.observe(snapshot, "pursuer", 0.0, (cue,)))
        self.assertGreater(sensor.last_boresight[1], 0.0)
        outside = frozen_mapping({
            **snapshot,
            "target": EntityState("target", "target", (100, 57.7, 0), (0, 0, 0)),
        })
        self.assertFalse(sensor.observe(outside, "pursuer", 0.0, (cue,)))


if __name__ == "__main__":
    unittest.main()
