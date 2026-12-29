"""Panda3D rendering of the sensor ranges described by MISSION records."""
from panda3d.core import TextNode, TransparencyAttrib


SENSOR_COLOR = (0.25, 0.90, 0.55, 0.12)
LABEL_COLOR = (0.33, 0.84, 0.75, 1.0)
LABEL_SCALE_M = 14.0


class SensorLayer:
    """Own one range sphere per sensor, fixed or attached to an entity.

    Fixed sensors are also labelled; owned ones would cover the entity label.
    """

    def __init__(self, parent, load_sphere):
        self.root = parent.attachNewNode("sensors")
        self._load_sphere = load_sphere
        self._sensors = []

    def apply_mission(self, sensors):
        """Rebuild every visual, since a new mission may reuse sensor IDs."""
        for _sensor, visual in self._sensors:
            visual.removeNode()
        self._sensors = [(sensor, self._create_visual(sensor)) for sensor in sensors
                         if float(sensor.get("range_m") or 0.0) > 0.0]

    def refresh_positions(self, entity_position):
        """Place sensors, using entity_position(id) for entity-owned ones."""
        for sensor, visual in self._sensors:
            owner_id = sensor.get("owner_entity_id")
            position = entity_position(owner_id) if owner_id else sensor.get("position_m")
            if position is None:
                visual.hide()
            else:
                visual.setPos(*position)
                visual.show()

    def _create_visual(self, sensor):
        visual = self.root.attachNewNode("sensor-{}".format(sensor["id"]))
        sphere = self._load_sphere()
        sphere.setName("range")
        sphere.reparentTo(visual)
        sphere.setScale(float(sensor["range_m"]))
        sphere.setColor(*SENSOR_COLOR)
        sphere.setTransparency(TransparencyAttrib.MAlpha)
        sphere.setRenderModeWireframe()
        if not sensor.get("owner_entity_id"):
            label = TextNode("sensor-label")
            label.setText("{} ({:.0f}m)".format(sensor["id"], float(sensor["range_m"])))
            label.setAlign(TextNode.ACenter)
            label.setTextColor(*LABEL_COLOR)
            label_path = visual.attachNewNode(label)
            label_path.setScale(LABEL_SCALE_M)
            label_path.setBillboardPointEye()
        visual.hide()
        return visual
