import unittest

from viewer.app import Camera3D, clip_screen_line


class Camera3DTests(unittest.TestCase):
    def test_focus_point_projects_to_canvas_center(self):
        camera = Camera3D()
        x, y, _ = camera.project(camera.focus_x, camera.focus_y, camera.focus_z, 800, 600)
        self.assertAlmostEqual(x, 400.0)
        self.assertAlmostEqual(y, 300.0)

    def test_dolly_stays_within_safe_bounds(self):
        camera = Camera3D()
        camera.dolly(.0001)
        self.assertEqual(camera.distance_m, 100.0)
        camera.dolly(1000)
        self.assertEqual(camera.distance_m, 10000.0)

    def test_reset_view_looks_down_from_positive_z(self):
        camera = Camera3D()
        self.assertLess(camera.pitch_rad, 0.0)

    def test_vertical_pan_moves_camera_focus_with_drag(self):
        camera = Camera3D()
        before = (camera.focus_x, camera.focus_y)
        camera.pan(0, -20)
        self.assertNotEqual((camera.focus_x, camera.focus_y), before)

    def test_screen_clipping_keeps_line_crossing_canvas(self):
        self.assertEqual(clip_screen_line(-100, 50, 900, 50, 800, 600),
                         (0.0, 50, 800.0, 50.0))

    def test_screen_clipping_discards_line_outside_canvas(self):
        self.assertIsNone(clip_screen_line(-100, -20, -10, -20, 800, 600))


if __name__ == "__main__":
    unittest.main()
