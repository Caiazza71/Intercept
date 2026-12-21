import unittest

from controllers.direct_pursuit import DirectPursuitController
from controllers.programs.runtime import diagnostic_frame, sensor_from_frame
from controllers.rk4_intercept import Rk4InterceptController


def sensor_frame(local_tracks):
    return {
        "version": 1, "type": "SENSOR", "sequence": 8, "time_s": .4,
        "pursuer": {"position_m": [0, 0, 0], "velocity_m_s": [20, 0, 0]},
        "local_tracks": local_tracks,
    }


class ExternalProgramTests(unittest.TestCase):
    def test_local_track_precedes_fusion_track(self):
        local = {"track_id": "target", "position_m": [100, 0, 0]}
        fusion = {"radar": {"target": {"track_id": "target", "position_m": [200, 0, 0]}}}
        sensor, source = sensor_from_frame(sensor_frame([local]), fusion)
        self.assertEqual(sensor.target_position_m, (100, 0, 0))
        self.assertEqual(source, "local")

    def test_rk4_program_diagnostic_contains_intent(self):
        sensor, source = sensor_from_frame(
            sensor_frame([{"track_id": "target", "position_m": [100, 20, 0],
                           "velocity_m_s": [0, 5, 0]}]), {})
        diagnostic, command = diagnostic_frame(Rk4InterceptController(), sensor, 8, source)
        self.assertEqual(diagnostic["type"], "DIAGNOSTIC")
        self.assertEqual(diagnostic["sequence"], 8)
        self.assertEqual(command.source, "rk4")

    def test_direct_program_diagnostic_uses_current_target(self):
        sensor, source = sensor_from_frame(
            sensor_frame([{"track_id": "target", "position_m": [100, 0, 0]}]), {})
        diagnostic, command = diagnostic_frame(DirectPursuitController(), sensor, 8, source)
        self.assertEqual(diagnostic["intercept_point_m"], [100, 0, 0])
        self.assertEqual(command.source, "direct")


if __name__ == "__main__":
    unittest.main()
