import json
import os
import socket
import tempfile
import unittest

from simhost.host import Host, RealtimePacer
from simhost.model import PursuerConfig, Scenario, TargetConfig


class HostTests(unittest.TestCase):
    def scenario(self):
        return Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((50, 0, 0), 10, ((25, 0, 10),), (0, 0, 0), .1))

    def make_host(self, **kwargs):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Host(self.scenario(), observer_port=0, output_directory=directory.name, **kwargs)

    def test_observer_receives_mission_and_state(self):
        host = self.make_host()
        client = socket.create_connection(host.listener.getsockname())
        client.settimeout(1)
        try:
            host.tick()
            payload = client.recv(4096).decode("ascii")
            self.assertIn('"type":"MISSION"', payload)
            self.assertIn('"type":"STATE"', payload)
        finally:
            client.close()
            host.close()

    def test_realtime_gate_waits_for_connection_and_play_command(self):
        host = self.make_host()
        client = socket.create_connection(host.listener.getsockname())
        client.settimeout(1)
        try:
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 0)
            client.recv(4096)
            client.sendall(b"PLAY\n")
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 1)
        finally:
            client.close()
            host.close()

    def test_no_wait_mode_steps_without_an_observer(self):
        host = self.make_host(wait_for_connection=False)
        try:
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 1)
        finally:
            host.close()

    def test_realtime_pacer_sleeps_to_fixed_tick_deadline(self):
        now = [10.0]
        sleeps = []
        pacer = RealtimePacer(.1, clock=lambda: now[0], sleep=sleeps.append)
        pacer.pace()
        self.assertAlmostEqual(sleeps[0], .1)
        self.assertEqual(pacer.overrun_count, 0)

    def test_realtime_pacer_reports_overrun_without_changing_dt(self):
        now = [10.0]
        pacer = RealtimePacer(.1, clock=lambda: now[0], sleep=lambda _delay: None)
        pacer.pace()
        now[0] = 10.25
        pacer.pace()
        self.assertEqual(pacer.overrun_count, 1)
        self.assertAlmostEqual(pacer.last_overrun_s, .05)
        self.assertEqual(pacer.dt_s, .1)

    def test_load_scenario_replaces_paused_world(self):
        host = self.make_host(wait_for_connection=False)
        scenario_file = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False)
        try:
            json.dump({
                "name": "Reloaded", "dt_s": .2, "max_time_s": 3, "hit_radius_m": 1,
                "entities": [{
                    "id": "pursuer", "program": "pursuer", "position_m": [0, 0, 0],
                    "speed_m_s": 20, "controller": {"type": "rk4", "parameters": {}},
                }, {
                    "id": "target", "program": "target", "position_m": [50, 0, 0],
                    "speed_m_s": 0, "final_target_m": [0, 0, 0],
                    "controller": {"type": "waypoint", "parameters": {
                        "waypoints": [], "waypoint_radius_m": 1,
                    }},
                }],
                "sensors": {
                    "static": [],
                    "dynamic": [],
                },
            }, scenario_file)
            scenario_file.close()
            host.playing = True
            host.load_scenario(scenario_file.name)
            self.assertEqual(host.simulation.scenario.name, "Reloaded")
            self.assertFalse(host.playing)
            self.assertEqual(host.simulation.state.sequence, 0)
        finally:
            scenario_file.close()
            host.close()
            os.unlink(scenario_file.name)


if __name__ == "__main__":
    unittest.main()
