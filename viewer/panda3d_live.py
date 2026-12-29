"""Panda3D live observer that renders protocol entities and sensors generically."""
import json
import math
import queue
import socket
import threading

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame, DirectLabel
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (CardMaker, LineSegs, MouseButton, Point2, Point3, TextNode,
                          TransparencyAttrib, Vec3)
from direct.task import Task

from viewer.mission_overlay import MissionOverlay


ENTITY_COLORS = {
    "friendly": (0.30, 0.75, 1.00, 1.0),
    "foe": (1.00, 0.32, 0.22, 1.0),
}
DEFAULT_ENTITY_COLOR = (0.88, 0.88, 0.88, 1.0)
SENSOR_COLOR = (0.25, 0.90, 0.55, 0.12)
VELOCITY_SCALE = 0.5
ENTITY_RADIUS_M = 12.0
CAMERA_START_M = (-400.0, -800.0, 400.0)
CAMERA_FOCUS_M = (400.0, 400.0, 0.0)
GROUND_GRID_EXTENT_M = 10000
GROUND_GRID_SPACING_M = 100
CAMERA_MIN_DISTANCE_M = 50.0
CAMERA_MAX_DISTANCE_M = 50000.0
CAMERA_MIN_PITCH_RAD = math.radians(2.0)
CAMERA_MAX_PITCH_RAD = math.radians(87.0)
PANEL_COLOR = (0.025, 0.055, 0.075, 0.96)
TEXT_PRIMARY = (0.91, 0.96, 0.97, 1.0)
TEXT_MUTED = (0.49, 0.65, 0.69, 1.0)
ACCENT_COLOR = (0.10, 0.80, 0.72, 1.0)
START_COLOR = (0.18, 0.60, 0.42, 1.0)


class LiveViewer(ShowBase):
    """Display live observer records without assuming pursuer/target field names."""

    def __init__(self, host="127.0.0.1", port=50202):
        super().__init__()
        self.host = host
        self.port = port
        self.records = queue.Queue()
        self.connection = None
        self.entity_nodes = {}
        self.sensor_nodes = {}
        self.entity_metadata = {}
        self.sensor_metadata = {}
        self._configure_camera_controls()

        self.setBackgroundColor(0.025, 0.075, 0.095, 1.0)
        self._apply_camera()
        self._add_ground()
        self._add_axes()
        self.mission_overlay = MissionOverlay(self.render)
        self._add_controls()
        self.taskMgr.add(self._consume_records, "consume-observer-records")
        self.taskMgr.add(self._update_camera_drag, "update-camera-drag")

    def _configure_camera_controls(self):
        self.disableMouse()
        self.camera_focus = Point3(*CAMERA_FOCUS_M)
        camera_offset = Vec3(*CAMERA_START_M) - self.camera_focus
        self.camera_distance_m = camera_offset.length()
        horizontal_distance = math.hypot(camera_offset.x, camera_offset.y)
        self.camera_yaw_rad = math.atan2(camera_offset.y, camera_offset.x)
        self.camera_pitch_rad = math.atan2(camera_offset.z, horizontal_distance)
        self.camera_drag_mode = None
        self.previous_mouse = None
        self.accept("wheel_up", self._zoom_camera, [0.85])
        self.accept("wheel_down", self._zoom_camera, [1.18])

    def _apply_camera(self):
        horizontal_distance = self.camera_distance_m * math.cos(self.camera_pitch_rad)
        position = Point3(
            self.camera_focus.x + horizontal_distance * math.cos(self.camera_yaw_rad),
            self.camera_focus.y + horizontal_distance * math.sin(self.camera_yaw_rad),
            self.camera_focus.z + self.camera_distance_m * math.sin(self.camera_pitch_rad),
        )
        self.cam.setPos(position)
        self.cam.lookAt(self.camera_focus)

    def _update_camera_drag(self, _task):
        if not self.mouseWatcherNode.hasMouse():
            self.camera_drag_mode = None
            self.previous_mouse = None
            return Task.cont
        mouse = self.mouseWatcherNode.getMouse()
        if self.mouseWatcherNode.isButtonDown(MouseButton.one()):
            drag_mode = "rotate"
        elif self.mouseWatcherNode.isButtonDown(MouseButton.three()):
            drag_mode = "pan"
        else:
            drag_mode = None
        if drag_mode != self.camera_drag_mode:
            self.camera_drag_mode = drag_mode
            self.previous_mouse = Point2(mouse) if drag_mode else None
            return Task.cont
        if drag_mode is None or self.previous_mouse is None:
            self.previous_mouse = Point2(mouse)
            return Task.cont
        delta_x = mouse.x - self.previous_mouse.x
        delta_y = mouse.y - self.previous_mouse.y
        self.previous_mouse = Point2(mouse)
        if drag_mode == "rotate":
            self.camera_yaw_rad -= delta_x * math.pi
            self.camera_pitch_rad = max(
                CAMERA_MIN_PITCH_RAD,
                min(CAMERA_MAX_PITCH_RAD,
                    self.camera_pitch_rad + delta_y * math.pi / 2.0))
        else:
            right = Vec3(-math.sin(self.camera_yaw_rad),
                         math.cos(self.camera_yaw_rad), 0.0)
            forward = Vec3(-math.cos(self.camera_yaw_rad),
                           -math.sin(self.camera_yaw_rad), 0.0)
            pan_scale = self.camera_distance_m * 0.7
            self.camera_focus -= right * (delta_x * pan_scale)
            self.camera_focus -= forward * (delta_y * pan_scale)
        self._apply_camera()
        return Task.cont

    def _zoom_camera(self, factor):
        self.camera_distance_m = max(
            CAMERA_MIN_DISTANCE_M,
            min(CAMERA_MAX_DISTANCE_M, self.camera_distance_m * factor))
        self._apply_camera()

    def _add_ground(self):
        maker = CardMaker("ground")
        maker.setFrame(-50000.0, 50000.0, -50000.0, 50000.0)
        ground = self.render.attachNewNode(maker.generate())
        ground.setP(90.0)
        ground.setColor(0.08, 0.17, 0.20, 1.0)
        ground.setTwoSided(True)

        grid = LineSegs("ground-grid")
        grid.setColor(0.16, 0.34, 0.38, 1.0)
        grid.setThickness(1.0)
        for coordinate in range(-GROUND_GRID_EXTENT_M,
                                GROUND_GRID_EXTENT_M + 1,
                                GROUND_GRID_SPACING_M):
            grid.moveTo(-GROUND_GRID_EXTENT_M, coordinate, 0.5)
            grid.drawTo(GROUND_GRID_EXTENT_M, coordinate, 0.5)
            grid.moveTo(coordinate, -GROUND_GRID_EXTENT_M, 0.5)
            grid.drawTo(coordinate, GROUND_GRID_EXTENT_M, 0.5)
        self.render.attachNewNode(grid.create())

    def _add_axes(self):
        axes = LineSegs("world-axes")
        axes.setThickness(3.0)
        for end, color in (
                ((2000.0, 0.0, 0.0), (0.90, 0.25, 0.22, 1.0)),
                ((0.0, 2000.0, 0.0), (0.30, 0.85, 0.38, 1.0)),
                ((0.0, 0.0, 500.0), (0.25, 0.55, 0.95, 1.0))):
            axes.setColor(*color)
            axes.moveTo(0.0, 0.0, 0.0)
            axes.drawTo(*end)
        self.render.attachNewNode(axes.create())

    def _add_controls(self):
        self.panel = DirectFrame(
            frameColor=PANEL_COLOR,
            frameSize=(-0.34, 0.34, -0.95, 0.95),
            relief=DGG.RIDGE,
            borderWidth=(0.012, 0.012),
            pos=(0.99, 0.0, 0.0),
        )
        self.panel_accent = DirectFrame(
            parent=self.panel,
            frameColor=ACCENT_COLOR,
            frameSize=(-0.30, 0.30, -0.012, 0.012),
            pos=(0.0, 0.0, 0.78),
        )
        self.title_label = DirectLabel(
            parent=self.panel, text="CONTROL SIM 3D", text_align=TextNode.ACenter,
            text_fg=TEXT_PRIMARY, text_scale=0.047, pos=(0.0, 0.0, 0.86),
        )
        self.mode_label = DirectLabel(
            parent=self.panel, text="LIVE OBSERVER", text_align=TextNode.ACenter,
            text_fg=TEXT_MUTED, text_scale=0.026, pos=(0.0, 0.0, 0.81),
        )
        self.status_card = DirectFrame(
            parent=self.panel, frameColor=(0.05, 0.12, 0.15, 1.0),
            frameSize=(-0.275, 0.275, -0.060, 0.060),
            relief=DGG.FLAT, pos=(0.0, 0.0, 0.67),
        )
        self.status = DirectLabel(
            parent=self.status_card, text="DISCONNECTED",
            text_align=TextNode.ACenter, text_fg=TEXT_MUTED,
            text_scale=0.029, pos=(0.0, 0.0, -0.010),
        )
        self.connect_button = DirectButton(
            parent=self.panel, text="CONNECT LIVE", text_scale=0.036,
            text_fg=TEXT_PRIMARY, frameColor=ACCENT_COLOR,
            frameSize=(-0.255, 0.255, -0.062, 0.062),
            relief=DGG.RAISED, borderWidth=(0.008, 0.008),
            pressEffect=1, command=self.connect, pos=(0.0, 0.0, 0.48),
        )
        self.start_button = DirectButton(
            parent=self.panel, text="START SIMULATION", text_scale=0.034,
            text_fg=TEXT_PRIMARY, frameColor=START_COLOR,
            frameSize=(-0.255, 0.255, -0.062, 0.062),
            relief=DGG.RAISED, borderWidth=(0.008, 0.008),
            pressEffect=1, command=self.start, pos=(0.0, 0.0, 0.31),
        )
        self.controls_label = DirectLabel(
            parent=self.panel, text="CAMERA CONTROLS", text_align=TextNode.ACenter,
            text_fg=TEXT_MUTED, text_scale=0.025, pos=(0.0, 0.0, 0.08),
        )
        self.controls_hint = DirectLabel(
            parent=self.panel,
            text="LEFT DRAG  ORBIT\nRIGHT DRAG  PAN\nWHEEL  ZOOM",
            text_align=TextNode.ACenter, text_fg=TEXT_PRIMARY,
            text_scale=0.028, text_wordwrap=18, pos=(0.0, 0.0, -0.06),
        )

    def connect(self):
        if self.connection is not None:
            self.status["text"] = "Already connected"
            return
        self.status["text"] = "Connecting..."
        threading.Thread(target=self._receive, daemon=True).start()

    def start(self):
        if self.connection is None:
            self.status["text"] = "Connect before starting"
            return
        try:
            self.connection.sendall(b"PLAY\n")
            self.status["text"] = "Running"
        except OSError as error:
            self.status["text"] = "Start failed: {}".format(error)

    def _receive(self):
        try:
            connection = socket.create_connection((self.host, self.port), timeout=3)
            # The timeout is for connecting only; a paused host sends nothing.
            connection.settimeout(None)
            self.connection = connection
            with connection.makefile("r") as stream:
                for line in stream:
                    self.records.put(json.loads(line))
        except (OSError, ValueError) as error:
            self.records.put({"type": "ERROR", "message": str(error)})
        finally:
            self.connection = None

    def _consume_records(self, _task):
        while True:
            try:
                record = self.records.get_nowait()
            except queue.Empty:
                break
            self._apply_record(record)
        return Task.cont

    def _apply_record(self, record):
        record_type = record.get("type")
        if record_type == "MISSION":
            self.entity_metadata = {
                entity["id"]: entity for entity in record.get("entities", ())
            }
            self.sensor_metadata = {
                sensor["id"]: sensor for sensor in record.get("sensors", ())
            }
            self._refresh_sensor_nodes()
            self.mission_overlay.apply_mission(record)
        elif record_type == "STATE":
            self._refresh_entities(record.get("entities", ()))
            self._refresh_sensor_positions()
            self.status["text"] = "t={:.2f}s | {}".format(
                record.get("time_s", 0.0), record.get("status", "running"))
        elif record_type == "ERROR":
            self.status["text"] = "Connection failed: {}".format(record["message"])

    def _refresh_entities(self, entities):
        received_ids = set()
        for entity in entities:
            entity_id = entity["id"]
            received_ids.add(entity_id)
            node = self.entity_nodes.get(entity_id)
            if node is None:
                node = self._create_entity_node(entity)
                self.entity_nodes[entity_id] = node
            node.setPos(*entity["position_m"])
            self._refresh_velocity(node, entity.get("velocity_m_s", (0.0, 0.0, 0.0)))
        for entity_id in set(self.entity_nodes) - received_ids:
            self.entity_nodes.pop(entity_id).removeNode()

    def _create_entity_node(self, entity):
        node = self.render.attachNewNode("entity-{}".format(entity["id"]))
        color = ENTITY_COLORS.get(entity.get("designation"), DEFAULT_ENTITY_COLOR)
        marker = self.loader.loadModel("models/misc/sphere")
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

    def _refresh_velocity(self, entity_node, velocity_m_s):
        previous = entity_node.find("**/velocity")
        if not previous.isEmpty():
            previous.removeNode()
        velocity = LineSegs("velocity")
        velocity.setColor(0.95, 0.95, 0.95, 1.0)
        velocity.setThickness(2.0)
        velocity.moveTo(0.0, 0.0, 0.0)
        velocity.drawTo(*(value * VELOCITY_SCALE for value in velocity_m_s))
        entity_node.attachNewNode(velocity.create())

    def _refresh_sensor_nodes(self):
        for sensor_id, sensor in self.sensor_metadata.items():
            if sensor_id in self.sensor_nodes:
                continue
            range_visual = self.loader.loadModel("models/misc/sphere")
            range_visual.reparentTo(self.render)
            range_visual.setScale(float(sensor.get("range_m", 0.0)))
            range_visual.setColor(*SENSOR_COLOR)
            range_visual.setTransparency(TransparencyAttrib.MAlpha)
            range_visual.setRenderModeWireframe()
            self.sensor_nodes[sensor_id] = range_visual
        for sensor_id in set(self.sensor_nodes) - set(self.sensor_metadata):
            self.sensor_nodes.pop(sensor_id).removeNode()
        self._refresh_sensor_positions()

    def _refresh_sensor_positions(self):
        for sensor_id, sensor in self.sensor_metadata.items():
            visual = self.sensor_nodes.get(sensor_id)
            if visual is None:
                continue
            owner_id = sensor.get("owner_entity_id")
            if owner_id:
                owner = self.entity_nodes.get(owner_id)
                if owner is None:
                    visual.hide()
                    continue
                visual.setPos(owner.getPos(self.render))
                visual.show()
            elif "position_m" in sensor:
                visual.setPos(*sensor["position_m"])
                visual.show()


def main():
    LiveViewer().run()


if __name__ == "__main__":
    main()
