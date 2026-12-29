"""Panda3D rendering of the route and objective described by MISSION records."""
from panda3d.core import LineSegs, TextNode


ROUTE_COLOR = (0.98, 0.76, 0.28, 1.0)
WAYPOINT_SIZE_M = 10.0
OBJECTIVE_SIZE_M = 18.0
LABEL_SCALE_M = 14.0


class MissionOverlay:
    """Own the mission visuals and rebuild them whenever a mission arrives."""

    def __init__(self, parent):
        self.root = parent.attachNewNode("mission-overlay")

    def apply_mission(self, record):
        """Replace the current visuals with those described by a MISSION record."""
        self.clear()
        objective = record.get("final_target_m")
        if record.get("show_mission_route", True):
            waypoints = tuple(record.get("waypoints") or ())
            route = waypoints + ((objective,) if objective is not None else ())
            self._add_route(route)
            for index, waypoint in enumerate(waypoints, 1):
                self._add_marker("waypoint-{}".format(index), waypoint,
                                 WAYPOINT_SIZE_M, "W{}".format(index))
        if objective is not None:
            self._add_marker("objective", objective, OBJECTIVE_SIZE_M, "Objective")

    def clear(self):
        self.root.getChildren().detach()

    def _add_route(self, route):
        if len(route) < 2:
            return
        lines = LineSegs("route")
        lines.setColor(*ROUTE_COLOR)
        lines.setThickness(2.0)
        lines.moveTo(*route[0])
        for point in route[1:]:
            lines.drawTo(*point)
        self.root.attachNewNode(lines.create())

    def _add_marker(self, name, position_m, size_m, text):
        """Draw a three-axis cross with a label that always faces the camera."""
        marker = self.root.attachNewNode(name)
        marker.setPos(*position_m)
        cross = LineSegs("cross")
        cross.setColor(*ROUTE_COLOR)
        cross.setThickness(3.0)
        for axis in ((size_m, 0.0, 0.0), (0.0, size_m, 0.0), (0.0, 0.0, size_m)):
            cross.moveTo(*(-value for value in axis))
            cross.drawTo(*axis)
        marker.attachNewNode(cross.create())
        label = TextNode("label")
        label.setText(text)
        label.setAlign(TextNode.ACenter)
        label.setTextColor(*ROUTE_COLOR)
        label_path = marker.attachNewNode(label)
        label_path.setPos(0.0, 0.0, size_m * 1.5)
        label_path.setScale(LABEL_SCALE_M)
        label_path.setBillboardPointEye()
