import unittest

try:
    from panda3d.core import NodePath
except ImportError:
    NodePath = None
else:
    from viewer.mission_overlay import MissionOverlay


@unittest.skipIf(NodePath is None, "Panda3D is not installed")
class MissionOverlayTests(unittest.TestCase):
    def setUp(self):
        self.overlay = MissionOverlay(NodePath("scene"))

    def names(self):
        return [node.getName() for node in self.overlay.root.getChildren()]

    def test_draws_route_waypoints_and_objective(self):
        self.overlay.apply_mission({
            "waypoints": [[1, 2, 3], [4, 5, 6]], "final_target_m": [7, 8, 9]})
        self.assertEqual(self.names(),
                         ["route", "waypoint-1", "waypoint-2", "objective"])
        position = self.overlay.root.find("objective").getPos()
        self.assertEqual(tuple(position), (7, 8, 9))

    def test_hidden_route_still_draws_objective(self):
        self.overlay.apply_mission({
            "waypoints": [[1, 2, 3]], "final_target_m": [7, 8, 9],
            "show_mission_route": False})
        self.assertEqual(self.names(), ["objective"])

    def test_new_mission_replaces_previous_visuals(self):
        self.overlay.apply_mission({
            "waypoints": [[1, 2, 3]], "final_target_m": [7, 8, 9]})
        self.overlay.apply_mission({"waypoints": [], "final_target_m": [0, 0, 0]})
        self.assertEqual(self.names(), ["objective"])

    def test_altitude_plane_is_drawn_at_its_altitude(self):
        self.overlay.apply_mission({"altitude_plane_m": 300.0})
        self.assertEqual(self.names(), ["altitude-plane"])
        low, high = self.overlay.root.find("**/surface").getTightBounds(
            self.overlay.root)
        self.assertAlmostEqual(low.z, 300.0, places=3)
        self.assertAlmostEqual(high.y, 1000.0, places=3)

    def test_missing_objective_is_supported(self):
        self.overlay.apply_mission({"waypoints": [], "final_target_m": None})
        self.assertEqual(self.names(), [])


if __name__ == "__main__":
    unittest.main()
