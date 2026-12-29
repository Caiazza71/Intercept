"""Panda3D rendering of the entities described by STATE records."""
from panda3d.core import LineSegs, TextNode


ENTITY_COLORS = {
    "friendly": (0.30, 0.75, 1.00, 1.0),
    "foe": (1.00, 0.32, 0.22, 1.0),
}
DEFAULT_ENTITY_COLOR = (0.88, 0.88, 0.88, 1.0)
VELOCITY_SCALE = 0.5
ENTITY_RADIUS_M = 12.0


class EntityLayer:
    """Own one marker, label, and velocity vector per entity ID."""

    def __init__(self, parent, load_sphere):
        self.root = parent.attachNewNode("entities")
        self._load_sphere = load_sphere
        self._nodes = {}

    def clear(self):
        for node in self._nodes.values():
            node.removeNode()
        self._nodes.clear()

    def position(self, entity_id):
        """Return the entity's displayed position, or None if it is not shown."""
        node = self._nodes.get(entity_id)
        return None if node is None else node.getPos()

    def apply_state(self, entities):
        received_ids = set()
        for entity in entities:
            entity_id = entity["id"]
            received_ids.add(entity_id)
            node = self._nodes.get(entity_id)
            if node is None:
                node = self._nodes[entity_id] = self._create_node(entity)
            node.setPos(*entity["position_m"])
            self._refresh_drop_line(node, entity)
            self._refresh_velocity(node, entity.get("velocity_m_s", (0.0, 0.0, 0.0)))
        for entity_id in set(self._nodes) - received_ids:
            self._nodes.pop(entity_id).removeNode()

    @staticmethod
    def _color(entity):
        return ENTITY_COLORS.get(entity.get("designation"), DEFAULT_ENTITY_COLOR)

    def _create_node(self, entity):
        node = self.root.attachNewNode("entity-{}".format(entity["id"]))
        color = self._color(entity)
        marker = self._load_sphere()
        marker.reparentTo(node)
        marker.setScale(ENTITY_RADIUS_M)
        marker.setColor(*color)
        label = TextNode("entity-label")
        label.setText(entity.get("title", entity["id"]))
        label.setAlign(TextNode.ACenter)
        label.setTextColor(*color)
        label_path = node.attachNewNode(label)
        label_path.setPos(0.0, 0.0, ENTITY_RADIUS_M * 1.8)
        label_path.setScale(14.0)
        label_path.setBillboardPointEye()
        return node

    def _refresh_drop_line(self, entity_node, entity):
        """Connect the marker to the ground so altitude is readable."""
        previous = entity_node.find("drop-line")
        if not previous.isEmpty():
            previous.removeNode()
        line = LineSegs("drop-line")
        line.setColor(*self._color(entity))
        line.moveTo(0.0, 0.0, 0.0)
        line.drawTo(0.0, 0.0, -entity["position_m"][2])
        entity_node.attachNewNode(line.create())

    def _refresh_velocity(self, entity_node, velocity_m_s):
        previous = entity_node.find("velocity")
        if not previous.isEmpty():
            previous.removeNode()
        velocity = LineSegs("velocity")
        velocity.setColor(0.95, 0.95, 0.95, 1.0)
        velocity.setThickness(2.0)
        velocity.moveTo(0.0, 0.0, 0.0)
        velocity.drawTo(*(value * VELOCITY_SCALE for value in velocity_m_s))
        entity_node.attachNewNode(velocity.create())
