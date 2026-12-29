"""Panda3D rendering of the sensor ranges described by MISSION records."""
from panda3d.core import TransparencyAttrib


SENSOR_COLOR = (0.25, 0.90, 0.55, 0.12)


class SensorLayer:
    """Own one range sphere per sensor, fixed or attached to an entity."""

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
        visual = self._load_sphere()
        visual.setName("sensor-{}".format(sensor["id"]))
        visual.reparentTo(self.root)
        visual.setScale(float(sensor["range_m"]))
        visual.setColor(*SENSOR_COLOR)
        visual.setTransparency(TransparencyAttrib.MAlpha)
        visual.setRenderModeWireframe()
        visual.hide()
        return visual
