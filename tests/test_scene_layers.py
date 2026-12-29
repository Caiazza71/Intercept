import unittest

try:
    from panda3d.core import NodePath
except ImportError:
    NodePath = None
else:
    from viewer.entity_layer import EntityLayer
    from viewer.sensor_layer import SensorLayer


@unittest.skipIf(NodePath is None, "Panda3D is not installed")
class SceneLayerTests(unittest.TestCase):
    def setUp(self):
        scene = NodePath("scene")
        self.entities = EntityLayer(scene, lambda: NodePath("sphere"))
        self.sensors = SensorLayer(scene, lambda: NodePath("sphere"))

    def test_entities_follow_state_and_removed_entities_disappear(self):
        self.entities.apply_state([
            {"id": "a", "position_m": [1, 2, 3]}, {"id": "b", "position_m": [4, 5, 6]}])
        self.entities.apply_state([{"id": "b", "position_m": [7, 8, 9]}])
        self.assertIsNone(self.entities.position("a"))
        self.assertEqual(tuple(self.entities.position("b")), (7, 8, 9))
        self.assertEqual(self.entities.root.getNumChildren(), 1)

    def test_clear_allows_reused_id_to_change_title(self):
        for title in ("Old", "New"):
            self.entities.clear()
            self.entities.apply_state([
                {"id": "a", "title": title, "position_m": [0, 0, 0]}])
            label = self.entities.root.find("**/entity-label").node()
            self.assertEqual(label.getText(), title)

    def test_drop_line_reaches_the_ground(self):
        self.entities.apply_state([{"id": "a", "position_m": [1, 2, 30]}])
        low, high = self.entities.root.find("**/drop-line").getTightBounds(
            self.entities.root)
        self.assertAlmostEqual(low.z, 0.0)
        self.assertAlmostEqual(high.z, 30.0)

    def test_reused_sensor_id_gets_new_range(self):
        for range_m in (1000.0, 800.0):
            self.sensors.apply_mission([
                {"id": "radar", "range_m": range_m, "position_m": [0, 0, 0]}])
            self.assertEqual(self.sensors.root.getNumChildren(), 1)
            self.assertEqual(self.sensors.root.find("**/range").getScale().x, range_m)
            self.assertEqual(self.sensors.root.find("**/sensor-label").node().getText(),
                             "radar ({:.0f}m)".format(range_m))

    def test_owned_sensor_follows_entity_and_hides_without_it(self):
        self.sensors.apply_mission([
            {"id": "local", "range_m": 10.0, "owner_entity_id": "a"}])
        visual = self.sensors.root.getChild(0)
        self.sensors.refresh_positions(self.entities.position)
        self.assertTrue(visual.isHidden())
        self.assertTrue(visual.find("sensor-label").isEmpty())
        self.entities.apply_state([{"id": "a", "position_m": [1, 2, 3]}])
        self.sensors.refresh_positions(self.entities.position)
        self.assertFalse(visual.isHidden())
        self.assertEqual(tuple(visual.getPos()), (1, 2, 3))


if __name__ == "__main__":
    unittest.main()
