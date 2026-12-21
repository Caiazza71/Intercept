import types
import unittest
import tempfile

from simhost.model import PursuerConfig, Scenario, TargetConfig
from simhost.telemetry import TelemetryWriter
from simhost.world import World
from viewer.app import Viewer3D, graph_series
from viewer.session import ViewerSession


class ViewerReplayTests(unittest.TestCase):
    def test_session_applies_mission_and_steps_replay_without_a_ui(self):
        session = ViewerSession()
        session.apply_live_record({
            "type": "MISSION", "waypoints": [[10, 0, 20]],
            "final_target_m": [0, 0, 0], "show_mission_route": True,
        })
        session.records = [
            {"type": "STATE", "sequence": 0},
            {"type": "STATE", "sequence": 1},
        ]
        session.mode = "replay"
        self.assertEqual(session.step_replay(1)["sequence"], 1)
        self.assertEqual(session.waypoints, [(10, 0, 20)])

    def test_graph_series_extracts_3d_speed_range_and_altitude(self):
        records = [{
            "time_s": 0.0,
            "pursuer_position_m": (0, 0, 10),
            "pursuer_velocity_m_s": (3, 4, 0),
            "target_position_m": (0, 0, 20),
            "target_velocity_m_s": (0, 0, 6),
        }]
        speed, target_range, altitude = graph_series(records)
        self.assertEqual(speed[3][0][1], [5.0])
        self.assertEqual(target_range[3][0][1], [10.0])
        self.assertEqual(altitude[3][1][1], [20])

    def test_loaded_replay_records_can_step_without_raw_csv_row(self):
        viewer = Viewer3D()
        try:
            viewer.records = [{
                "type": "STATE", "sequence": 0, "time_s": 0.0,
                "pursuer_position_m": (0.0, 0.0, 0.0),
                "pursuer_velocity_m_s": (0.0, 0.0, 0.0),
                "target_position_m": (10.0, 0.0, 0.0),
                "target_velocity_m_s": (0.0, 0.0, 0.0),
                "target_waypoint_index": 0, "status": "running",
            }, {
                "type": "STATE", "sequence": 1, "time_s": 0.1,
                "pursuer_position_m": (1.0, 0.0, 0.0),
                "pursuer_velocity_m_s": (10.0, 0.0, 0.0),
                "target_position_m": (9.0, 0.0, 0.0),
                "target_velocity_m_s": (-10.0, 0.0, 0.0),
                "target_waypoint_index": 0, "status": "running",
            }]
            viewer.show_replay_record()
            viewer.step_replay(1)
            self.assertEqual(viewer.replay_state["sequence"], 1)
        finally:
            viewer.destroy()

    def test_completed_run_loads_at_final_frame(self):
        scenario = Scenario(
            "test", .1, 1, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((30, 0, 0), 5, (), (0, 0, 0), .1))
        with tempfile.TemporaryDirectory() as directory:
            world = World(scenario)
            telemetry = TelemetryWriter(directory, scenario)
            telemetry.write(world.state)
            world.step()
            telemetry.write(world.state)
            telemetry.close()
            viewer = Viewer3D()
            try:
                viewer.enter_replay_mode()
                viewer.load_replay_csv(telemetry.csv_path, seek_end=True)
                self.assertEqual(viewer.replay_state["sequence"], 1)
            finally:
                viewer.destroy()

    def test_connect_resets_terminal_live_mode(self):
        viewer = Viewer3D()
        try:
            viewer.enter_live_mode()
            viewer.live_finished = True
            viewer.build_controls()
            viewer.connect_live()
            self.assertFalse(viewer.live_finished)
        finally:
            viewer.destroy()

    def test_wasd_pans_and_arrow_keys_orbit_camera(self):
        viewer = Viewer3D()
        try:
            initial_focus = (viewer.camera.focus_x, viewer.camera.focus_y)
            viewer.handle_keypress(types.SimpleNamespace(keysym="w"))
            viewer.handle_keypress(types.SimpleNamespace(keysym="D"))
            self.assertNotEqual((viewer.camera.focus_x, viewer.camera.focus_y), initial_focus)

            initial_angles = (viewer.camera.yaw_rad, viewer.camera.pitch_rad)
            viewer.handle_keypress(types.SimpleNamespace(keysym="Right"))
            viewer.handle_keypress(types.SimpleNamespace(keysym="Up"))
            self.assertNotEqual((viewer.camera.yaw_rad, viewer.camera.pitch_rad), initial_angles)
        finally:
            viewer.destroy()

    def test_space_hotkey_starts_live_and_toggles_replay(self):
        class FakeSocket:
            def __init__(self):
                self.sent = []

            def sendall(self, data):
                self.sent.append(data)

        viewer = Viewer3D()
        try:
            viewer.enter_live_mode()
            viewer.live_socket = FakeSocket()
            viewer.handle_keypress(types.SimpleNamespace(keysym="space"))
            self.assertEqual(viewer.live_socket.sent, [b"PLAY\n"])

            viewer.enter_replay_mode()
            viewer.records = [{"sequence": 0, "time_s": 0.0}]
            self.assertFalse(viewer.replay_playing)
            viewer.handle_keypress(types.SimpleNamespace(keysym="space"))
            self.assertTrue(viewer.replay_playing)
            viewer.handle_keypress(types.SimpleNamespace(keysym="space"))
            self.assertFalse(viewer.replay_playing)
        finally:
            viewer.destroy()


if __name__ == "__main__":
    unittest.main()
