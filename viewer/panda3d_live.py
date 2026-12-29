"""Panda3D live observer that renders protocol entities and sensors generically."""
from direct.gui.DirectGui import DGG, DirectButton, DirectFrame, DirectLabel
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (CardMaker, LineSegs, MouseButton, Point2, TextNode)
from direct.task import Task

from viewer.entity_layer import EntityLayer
from viewer.live_connection import LiveConnection
from viewer.mission_overlay import MissionOverlay
from viewer.orbit_camera import OrbitCamera
from viewer.sensor_layer import SensorLayer


CAMERA_START_M = (-400.0, -800.0, 400.0)
CAMERA_FOCUS_M = (400.0, 400.0, 0.0)
GROUND_GRID_EXTENT_M = 10000
GROUND_GRID_SPACING_M = 100
ORBIT_KEY_STEP = 0.025
PAN_KEY_STEP = 0.04
ORBIT_KEYS = {
    "arrow_left": (-ORBIT_KEY_STEP, 0.0),
    "arrow_right": (ORBIT_KEY_STEP, 0.0),
    "arrow_up": (0.0, ORBIT_KEY_STEP),
    "arrow_down": (0.0, -ORBIT_KEY_STEP),
}
PAN_KEYS = {
    "w": (0.0, -PAN_KEY_STEP),
    "s": (0.0, PAN_KEY_STEP),
    "a": (PAN_KEY_STEP, 0.0),
    "d": (-PAN_KEY_STEP, 0.0),
}
PANEL_COLOR = (0.025, 0.055, 0.075, 0.96)
TEXT_PRIMARY = (0.91, 0.96, 0.97, 1.0)
TEXT_MUTED = (0.49, 0.65, 0.69, 1.0)
ACCENT_COLOR = (0.10, 0.80, 0.72, 1.0)
START_COLOR = (0.18, 0.60, 0.42, 1.0)
TRANSPARENT = (0.0, 0.0, 0.0, 0.0)
PANEL_HALF_WIDTH = 0.34


class LiveViewer(ShowBase):
    """Display live observer records without assuming pursuer/target field names."""

    def __init__(self, host="127.0.0.1", port=50202):
        super().__init__()
        self.connection = LiveConnection(host, port)
        self.last_state_text = None
        self._configure_camera_controls()

        self.setBackgroundColor(0.025, 0.075, 0.095, 1.0)
        self._apply_camera()
        self._add_ground()
        self._add_axes()
        self.mission_overlay = MissionOverlay(self.render)
        self.entity_layer = EntityLayer(self.render, self._load_sphere)
        self.sensor_layer = SensorLayer(self.render, self._load_sphere)
        self._add_controls()
        self.taskMgr.add(self._consume_records, "consume-observer-records")
        self.taskMgr.add(self._update_camera_drag, "update-camera-drag")

    def _configure_camera_controls(self):
        self.disableMouse()
        self.orbit_camera = OrbitCamera(CAMERA_START_M, CAMERA_FOCUS_M)
        self.camera_drag_mode = None
        self.previous_mouse = None
        # GUI regions swallow these events, so presses on the panel never drag.
        for modifier in ("", "shift-", "control-", "alt-"):
            self.accept(modifier + "mouse1", self._start_camera_drag, ["rotate"])
            self.accept(modifier + "mouse3", self._start_camera_drag, ["pan"])
        self.accept("wheel_up", self._zoom_camera, [0.85])
        self.accept("wheel_down", self._zoom_camera, [1.18])
        for keys, move in ((ORBIT_KEYS, self._orbit_camera), (PAN_KEYS, self._pan_camera)):
            for key, step in keys.items():
                self.accept(key, move, list(step))
                self.accept(key + "-repeat", move, list(step))
        self.accept("space", self.start)

    def _apply_camera(self):
        self.cam.setPos(*self.orbit_camera.position_m)
        self.cam.lookAt(*self.orbit_camera.focus_m)

    def _orbit_camera(self, delta_x, delta_y):
        self.orbit_camera.orbit(delta_x, delta_y)
        self._apply_camera()

    def _pan_camera(self, delta_x, delta_y):
        self.orbit_camera.pan(delta_x, delta_y)
        self._apply_camera()

    def _zoom_camera(self, factor):
        self.orbit_camera.zoom(factor)
        self._apply_camera()

    def _reset_camera(self):
        self.orbit_camera.reset()
        self._apply_camera()

    def _start_camera_drag(self, mode):
        if self.mouseWatcherNode.hasMouse():
            self.camera_drag_mode = mode
            self.previous_mouse = Point2(self.mouseWatcherNode.getMouse())

    def _update_camera_drag(self, _task):
        if self.camera_drag_mode is None:
            return Task.cont
        button = (MouseButton.one() if self.camera_drag_mode == "rotate"
                  else MouseButton.three())
        if (not self.mouseWatcherNode.hasMouse() or
                not self.mouseWatcherNode.isButtonDown(button)):
            self.camera_drag_mode = None
            self.previous_mouse = None
            return Task.cont
        mouse = self.mouseWatcherNode.getMouse()
        delta_x = mouse.x - self.previous_mouse.x
        delta_y = mouse.y - self.previous_mouse.y
        self.previous_mouse = Point2(mouse)
        if self.camera_drag_mode == "rotate":
            self._orbit_camera(delta_x, delta_y)
        else:
            self._pan_camera(delta_x, delta_y)
        return Task.cont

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
            parent=self.a2dRightCenter,
            state=DGG.NORMAL,
            frameColor=PANEL_COLOR,
            frameSize=(-PANEL_HALF_WIDTH, PANEL_HALF_WIDTH, -0.95, 0.95),
            relief=DGG.RIDGE,
            borderWidth=(0.012, 0.012),
            pos=(-PANEL_HALF_WIDTH - 0.02, 0.0, 0.0),
        )
        self.panel_accent = DirectFrame(
            parent=self.panel,
            frameColor=ACCENT_COLOR,
            frameSize=(-0.30, 0.30, -0.012, 0.012),
            pos=(0.0, 0.0, 0.78),
        )
        self.title_label = DirectLabel(
            parent=self.panel, frameColor=TRANSPARENT, text="CONTROL SIM 3D", text_align=TextNode.ACenter,
            text_fg=TEXT_PRIMARY, text_scale=0.047, pos=(0.0, 0.0, 0.86),
        )
        self.mode_label = DirectLabel(
            parent=self.panel, frameColor=TRANSPARENT, text="LIVE OBSERVER", text_align=TextNode.ACenter,
            text_fg=TEXT_MUTED, text_scale=0.026, pos=(0.0, 0.0, 0.81),
        )
        self.status_card = DirectFrame(
            parent=self.panel, frameColor=(0.05, 0.12, 0.15, 1.0),
            frameSize=(-0.275, 0.275, -0.060, 0.060),
            relief=DGG.FLAT, pos=(0.0, 0.0, 0.67),
        )
        self.status = DirectLabel(
            parent=self.status_card, frameColor=TRANSPARENT, text="DISCONNECTED",
            text_align=TextNode.ACenter, text_fg=TEXT_MUTED,
            text_scale=0.029, text_wordwrap=17, pos=(0.0, 0.0, 0.004),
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
        self.reset_button = DirectButton(
            parent=self.panel, text="RESET VIEW", text_scale=0.030,
            text_fg=TEXT_PRIMARY, frameColor=(0.12, 0.24, 0.29, 1.0),
            frameSize=(-0.255, 0.255, -0.048, 0.048),
            relief=DGG.RAISED, borderWidth=(0.008, 0.008),
            pressEffect=1, command=self._reset_camera, pos=(0.0, 0.0, 0.16),
        )
        self.controls_label = DirectLabel(
            parent=self.panel, frameColor=TRANSPARENT, text="CONTROLS", text_align=TextNode.ACenter,
            text_fg=TEXT_MUTED, text_scale=0.025, pos=(0.0, 0.0, 0.03),
        )
        self.controls_hint = DirectLabel(
            parent=self.panel, frameColor=TRANSPARENT,
            text="LEFT DRAG / ARROWS  ORBIT\nRIGHT DRAG / WASD  PAN\n"
                 "WHEEL  ZOOM\nSPACE  START",
            text_align=TextNode.ACenter, text_fg=TEXT_PRIMARY,
            text_scale=0.028, text_wordwrap=22, pos=(0.0, 0.0, -0.05),
        )

    def _load_sphere(self):
        return self.loader.loadModel("models/misc/sphere")

    def connect(self):
        if self.connection.connect():
            self.status["text"] = "Connecting..."
        elif self.connection.connected:
            self.status["text"] = "Already connected"

    def start(self):
        if not self.connection.connected:
            self.status["text"] = "Connect before starting"
            return
        try:
            self.connection.send("PLAY")
            self.status["text"] = "Running"
        except OSError as error:
            self.status["text"] = "Start failed: {}".format(error)

    def _consume_records(self, _task):
        for record in self.connection.drain():
            self._apply_record(record)
        return Task.cont

    def _apply_record(self, record):
        record_type = record.get("type")
        if record_type == "MISSION":
            self.last_state_text = None
            self.entity_layer.clear()
            self.sensor_layer.apply_mission(record.get("sensors", ()))
            self.mission_overlay.apply_mission(record)
            self._refresh_sensor_positions()
        elif record_type == "STATE":
            self.entity_layer.apply_state(record.get("entities", ()))
            self._refresh_sensor_positions()
            self.last_state_text = "t={:.2f}s | {}".format(
                record.get("time_s", 0.0), record.get("status", "running"))
            self.status["text"] = self.last_state_text
        elif record_type == "DISCONNECTED":
            self.status["text"] = "DISCONNECTED" + (
                "\n" + self.last_state_text if self.last_state_text else "")
        elif record_type == "ERROR":
            self.status["text"] = "Connection failed: {}".format(record["message"])

    def _refresh_sensor_positions(self):
        self.sensor_layer.refresh_positions(self.entity_layer.position)


def main():
    LiveViewer().run()


if __name__ == "__main__":
    main()
