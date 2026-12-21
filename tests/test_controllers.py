import unittest

from controllers import create_controller
from controllers.base import Sensor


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


if __name__ == "__main__":
    unittest.main()
