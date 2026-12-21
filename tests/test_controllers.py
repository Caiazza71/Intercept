import unittest

from controllers import create_controller
from controllers.base import Sensor
from controllers.ground_follow import desired_velocity


def sensor():
    return Sensor(
        (0, 0, 0), (40, 0, 0), (100, 20, 10), (-10, 5, 0),
        80, 25, 35, .05)


class ControllerTests(unittest.TestCase):
    def test_direct_controller_returns_a_named_command(self):
        command = create_controller("direct").command_for(sensor())
        self.assertEqual(command.source, "direct")
        self.assertEqual(len(command.acceleration_m_s2), 3)

    def test_rk4_controller_returns_a_named_command(self):
        command = create_controller("rk4").command_for(sensor())
        self.assertEqual(command.source, "rk4")
        self.assertEqual(len(command.acceleration_m_s2), 3)

    def test_rk4_aim_point_leads_a_lateral_target(self):
        controller = create_controller("rk4")
        aim = controller.aim_point(sensor())
        self.assertGreater(aim[1], sensor().target_position_m[1])

    def test_ground_follow_changes_altitude_at_configured_rate_while_advancing(self):
        profile = {
            "ground_altitude_m": 0,
            "cruise_height_m": 150,
            "descent_start_range_m": 300,
            "max_altitude_change_rate_m_s": 30,
            "altitude_hold_gain_s_inv": .5,
        }
        climbing = desired_velocity((0, 0, 0), (1000, 0, 0), 100, profile, .1)
        descending = desired_velocity((900, 0, 150), (1000, 0, 0), 100, profile, .1)
        self.assertEqual(climbing[2], 30)
        self.assertGreater(climbing[0], 0)
        self.assertEqual(descending[2], -30)
        self.assertGreater(descending[0], 0)


if __name__ == "__main__":
    unittest.main()
