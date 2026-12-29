import unittest

from viewer.orbit_camera import MAX_DISTANCE_M, MAX_PITCH_RAD, OrbitCamera


class OrbitCameraTests(unittest.TestCase):
    def setUp(self):
        self.camera = OrbitCamera((0.0, -100.0, 50.0), (0.0, 0.0, 0.0))

    def assertPoint(self, actual, expected):
        for a, b in zip(actual, expected):
            self.assertAlmostEqual(a, b)

    def test_starts_at_requested_position(self):
        self.assertPoint(self.camera.position_m, (0.0, -100.0, 50.0))

    def test_pan_moves_focus_against_the_drag(self):
        self.camera.pan(0.0, -0.1)
        self.assertGreater(self.camera.focus_m[1], 0.0)
        self.camera.reset()
        self.camera.pan(-0.1, 0.0)
        self.assertGreater(self.camera.focus_m[0], 0.0)

    def test_orbit_and_zoom_are_limited(self):
        self.camera.orbit(0.0, 100.0)
        self.camera.zoom(1e9)
        self.assertEqual(self.camera.pitch_rad, MAX_PITCH_RAD)
        self.assertEqual(self.camera.distance_m, MAX_DISTANCE_M)

    def test_reset_restores_the_starting_view(self):
        self.camera.orbit(0.2, 0.1)
        self.camera.pan(0.3, 0.4)
        self.camera.zoom(2.0)
        self.camera.reset()
        self.assertPoint(self.camera.position_m, (0.0, -100.0, 50.0))
        self.assertPoint(self.camera.focus_m, (0.0, 0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
