"""Minimal live-only Open3D viewer baseline."""
import json
import queue
import socket
import threading

import numpy as np
import open3d as o3d
from open3d.visualization import gui, rendering


class LiveViewer:
    CAMERA_MIN_Z_M = 1.0
    CAMERA_FOCUS_M = (200.0, 200.0, 20.0)
    CAMERA_START_M = (-800.0, -800.0, 1000.0)

    def __init__(self):
        gui.Application.instance.initialize()
        self.window = gui.Application.instance.create_window("ControlSim3D - Live", 1280, 820)
        self.scene = gui.SceneWidget()
        self.scene.scene = rendering.Open3DScene(self.window.renderer)
        self.scene.scene.set_background((0.025, 0.075, 0.095, 1.0))
        self.queue = queue.Queue()
        self.socket = None
        self.entities = set()

        self.panel = gui.Vert(8, gui.Margins(12, 12, 12, 12))
        self.status = gui.Label("Disconnected")
        self.panel.add_child(gui.Label("ControlSim3D Live"))
        self.panel.add_child(self.status)
        connect = gui.Button("Connect Live")
        connect.set_on_clicked(self.connect)
        self.panel.add_child(connect)
        start = gui.Button("Start")
        start.set_on_clicked(self.start)
        self.panel.add_child(start)
        self.window.add_child(self.scene)
        self.window.add_child(self.panel)
        self.window.set_on_layout(self.layout)
        self.window.set_on_tick_event(self.tick)
        self.add_ground()
        self.add_axes()

    def layout(self, layout_context):
        frame = self.window.content_rect
        panel_width = 240
        self.scene.frame = gui.Rect(frame.x, frame.y, frame.width - panel_width, frame.height)
        self.panel.frame = gui.Rect(frame.x + frame.width - panel_width, frame.y,
                                    panel_width, frame.height)

    def add_ground(self):
        # Rendering cannot use a literal infinite mesh. This 100 km surface
        # behaves as an unbounded ground plane at the simulation's scale.
        ground = o3d.geometry.TriangleMesh.create_box(100000.0, 100000.0, 1.0)
        ground.translate((-50000.0, -50000.0, -1.0))
        material = rendering.MaterialRecord()
        material.shader = "defaultUnlit"
        material.base_color = (0.08, 0.17, 0.20, 1.0)
        self.scene.scene.add_geometry("ground", ground, material)
        camera_reference = o3d.geometry.TriangleMesh.create_box(1000.0, 1000.0, 600.0)
        self.scene.setup_camera(60.0, camera_reference.get_axis_aligned_bounding_box(),
                                self.CAMERA_FOCUS_M)
        self.scene.scene.camera.look_at(
            np.asarray(self.CAMERA_FOCUS_M), np.asarray(self.CAMERA_START_M),
            np.asarray((0.0, 0.0, 1.0)))

    def add_axes(self):
        """Add persistent X/Y/Z reference axes through the world origin."""
        horizontal_axis_length = 2000.0
        vertical_axis_length = 500.0
        axes = o3d.geometry.LineSet()
        axes.points = o3d.utility.Vector3dVector((
            (0.0, 0.0, 0.0), (horizontal_axis_length, 0.0, 0.0),
            (0.0, 0.0, 0.0), (0.0, horizontal_axis_length, 0.0),
            (0.0, 0.0, 0.0), (0.0, 0.0, vertical_axis_length),
        ))
        axes.lines = o3d.utility.Vector2iVector(((0, 1), (2, 3), (4, 5)))
        axes.colors = o3d.utility.Vector3dVector((
            (0.90, 0.25, 0.22),  # X
            (0.30, 0.85, 0.38),  # Y
            (0.25, 0.55, 0.95),  # Z
        ))
        material = rendering.MaterialRecord()
        material.shader = "unlitLine"
        material.line_width = 3.0
        self.scene.scene.add_geometry("world-axes", axes, material)

    def connect(self):
        self.status.text = "Connecting..."

        def receive():
            try:
                self.socket = socket.create_connection(("127.0.0.1", 50202), timeout=3)
                with self.socket.makefile("r") as stream:
                    for line in stream:
                        self.queue.put(json.loads(line))
            except (OSError, ValueError) as error:
                self.queue.put({"type": "ERROR", "message": str(error)})

        threading.Thread(target=receive, daemon=True).start()

    def start(self):
        if not self.socket:
            self.status.text = "Connect before starting"
            return
        self.socket.sendall(b"PLAY\n")
        self.status.text = "Running"

    def tick(self):
        self.constrain_camera()
        while True:
            try:
                record = self.queue.get_nowait()
            except queue.Empty:
                return True
            if record["type"] == "ERROR":
                self.status.text = record["message"]
            elif record["type"] == "STATE":
                self.render_state(record)
                self.status.text = "{} | t {:.2f}s".format(
                    record["status"], record["time_s"])

    def constrain_camera(self):
        """Keep native orbit controls from placing the camera below ground."""
        view_matrix = np.asarray(self.scene.scene.camera.get_view_matrix())
        eye = np.linalg.inv(view_matrix)[:3, 3]
        if eye[2] >= self.CAMERA_MIN_Z_M:
            return
        eye[2] = self.CAMERA_MIN_Z_M
        self.scene.scene.camera.look_at(
            np.asarray(self.CAMERA_FOCUS_M), eye, np.asarray((0.0, 0.0, 1.0)))

    def render_state(self, state):
        for name in self.entities:
            self.scene.scene.remove_geometry(name)
        self.entities.clear()
        self.add_entity("pursuer", state["pursuer_position_m"], (0.95, 0.74, 0.29, 1.0))
        self.add_entity("target", state["target_position_m"], (0.89, 0.34, 0.27, 1.0))

    def add_entity(self, name, position, color):
        mesh = o3d.geometry.TriangleMesh.create_sphere(radius=8.0)
        mesh.translate(position)
        mesh.compute_vertex_normals()
        material = rendering.MaterialRecord()
        material.shader = "defaultLit"
        material.base_color = color
        self.scene.scene.add_geometry(name, mesh, material)
        self.entities.add(name)

    def run(self):
        try:
            gui.Application.instance.run()
        finally:
            # Open3D 0.20 exposes quit(), not terminate().
            gui.Application.instance.quit()


def main():
    LiveViewer().run()
