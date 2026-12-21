"""Native Open3D viewer shell and incremental live/replay controls."""
import json
import queue
import socket
import threading
import time

import numpy as np
import open3d as o3d
from open3d.visualization import gui, rendering
from viewer.session import ViewerSession


GRID_COLOR = (0.14, 0.25, 0.30)
PURSUER_COLOR = (0.95, 0.74, 0.29)
TARGET_COLOR = (0.89, 0.34, 0.27)
OBJECTIVE_COLOR = (0.95, 0.40, 0.35)


def ground_grid(size_m=1000, step_m=50):
    """Create the static X/Y ground grid as a single LineSet."""
    points, lines = [], []
    for value in range(0, size_m + step_m, step_m):
        first = len(points)
        points.extend(((value, 0, 0), (value, size_m, 0),
                       (0, value, 0), (size_m, value, 0)))
        lines.extend(((first, first + 1), (first + 2, first + 3)))
    # Open3D rejects a perfectly flat LineSet as having an empty AABB. This
    # imperceptible anchor preserves the ground-grid appearance and 3D bounds.
    anchor = len(points)
    points.extend(((0, 0, 0), (0, 0, .001)))
    lines.append((anchor, anchor + 1))
    grid = o3d.geometry.LineSet(
        o3d.utility.Vector3dVector(np.asarray(points, dtype=float)),
        o3d.utility.Vector2iVector(np.asarray(lines, dtype=int)))
    grid.colors = o3d.utility.Vector3dVector([GRID_COLOR] * len(lines))
    return grid


def line_set(points, lines, color):
    geometry = o3d.geometry.LineSet(
        o3d.utility.Vector3dVector(np.asarray(points, dtype=float)),
        o3d.utility.Vector2iVector(np.asarray(lines, dtype=int)))
    geometry.colors = o3d.utility.Vector3dVector([color] * len(lines))
    return geometry


class Open3DViewer:
    """Initial native scene window; live/replay controls are added incrementally."""

    def __init__(self, width=1280, height=820):
        app = gui.Application.instance
        app.initialize()
        self.window = app.create_window("ControlSim3D", width, height)
        self.scene_widget = gui.SceneWidget()
        self.scene_widget.scene = rendering.Open3DScene(self.window.renderer)
        self.scene_widget.scene.set_background((0.025, 0.075, 0.095, 1.0))
        self.session = ViewerSession()
        self.live_socket = None
        self.live_queue = queue.Queue()
        self.replay_playing = False
        self.replay_last_wall_s = 0.0
        self._build_controls()
        self.window.add_child(self.scene_widget)
        self.window.add_child(self.controls)
        self.window.set_on_layout(self._layout)
        self.window.set_on_tick_event(self._on_tick)
        self._dynamic_names = set()
        self._add_static_scene()

    def _layout(self, layout_context):
        bounds = self.window.content_rect
        panel_width = 260
        self.scene_widget.frame = gui.Rect(bounds.x, bounds.y,
                                           bounds.width - panel_width, bounds.height)
        self.controls.frame = gui.Rect(bounds.get_right() - panel_width, bounds.y,
                                       panel_width, bounds.height)

    def _build_controls(self):
        self.controls = gui.Vert(8, gui.Margins(12, 12, 12, 12))
        self.controls.add_child(gui.Label("ControlSim3D"))
        self.status_label = gui.Label("Live: disconnected")
        self.controls.add_child(self.status_label)
        connect = gui.Button("Connect Live")
        connect.set_on_clicked(self.connect_live)
        self.controls.add_child(connect)
        start = gui.Button("Start")
        start.set_on_clicked(self.play_live)
        self.controls.add_child(start)
        load_scenario = gui.Button("Load Scenario")
        load_scenario.set_on_clicked(self.open_scenario_dialog)
        self.controls.add_child(load_scenario)
        replay_latest = gui.Button("Replay Latest Run")
        replay_latest.set_on_clicked(self.load_latest_replay)
        self.controls.add_child(replay_latest)
        self.controls.add_fixed(12)
        open_replay = gui.Button("Open Replay CSV")
        open_replay.set_on_clicked(self.open_replay_dialog)
        self.controls.add_child(open_replay)
        previous = gui.Button("Previous")
        previous.set_on_clicked(lambda: self.step_replay(-1))
        self.controls.add_child(previous)
        next_frame = gui.Button("Next")
        next_frame.set_on_clicked(lambda: self.step_replay(1))
        self.controls.add_child(next_frame)
        self.play_button = gui.Button("Play Replay")
        self.play_button.set_on_clicked(self.toggle_replay)
        self.controls.add_child(self.play_button)
        self.timeline = gui.Slider(gui.Slider.INT)
        self.timeline.set_limits(0, 0)
        self.timeline.set_on_value_changed(self.seek_replay)
        self.controls.add_child(self.timeline)

    def _add_static_scene(self):
        material = rendering.MaterialRecord()
        material.shader = "unlitLine"
        material.line_width = 1.0
        grid = ground_grid()
        self.scene_widget.scene.add_geometry("ground-grid", grid, material)
        # Use the actual non-empty geometry bounds; constructing a standalone
        # AABB triggers a native precondition failure in Open3D 0.20 on Windows.
        bounds = grid.get_axis_aligned_bounding_box()
        bounds.max_bound = (1000, 1000, 600)
        self.scene_widget.setup_camera(60.0, bounds, (500, 500, 100))

    def update_session(self, session):
        """Render the current UI-neutral session state into the native scene."""
        self._clear_dynamic_scene()
        self._add_mission_geometry(session)
        if session.current_state:
            self._add_state_geometry(session.current_state)

    def connect_live(self):
        self.session.reset_live()
        self.status_label.text = "Live: connecting..."

        def receive():
            try:
                sock = socket.create_connection(("127.0.0.1", 50202), timeout=3)
                self.live_socket = sock
                with sock.makefile("r") as stream:
                    for line in stream:
                        self.live_queue.put(json.loads(line))
            except (OSError, ValueError) as error:
                self.live_queue.put({"type": "ERROR", "message": str(error)})

        threading.Thread(target=receive, daemon=True).start()

    def play_live(self):
        if not self.live_socket:
            self.status_label.text = "Live: connect before starting"
            return
        try:
            self.live_socket.sendall(b"PLAY\n")
            self.status_label.text = "Live: running"
        except OSError as error:
            self.status_label.text = "Live: {}".format(error)

    def open_replay_dialog(self):
        dialog = gui.FileDialog(gui.FileDialog.OPEN, "Open telemetry CSV",
                                self.window.theme)
        dialog.add_filter(".csv", "Telemetry CSV")
        dialog.set_on_cancel(self.window.close_dialog)
        dialog.set_on_done(self._load_replay_dialog_result)
        self.window.show_dialog(dialog)

    def open_scenario_dialog(self):
        dialog = gui.FileDialog(gui.FileDialog.OPEN, "Load scenario JSON",
                                self.window.theme)
        dialog.add_filter(".json", "Scenario JSON")
        dialog.set_on_cancel(self.window.close_dialog)
        dialog.set_on_done(self._load_scenario_dialog_result)
        self.window.show_dialog(dialog)

    def _load_scenario_dialog_result(self, path):
        self.window.close_dialog()
        if not self.live_socket:
            self.status_label.text = "Live: connect before loading a scenario"
            return
        try:
            self.live_socket.sendall(
                ("LOAD_SCENARIO {}\n".format(path)).encode("utf-8"))
            self.status_label.text = "Live: scenario requested"
        except OSError as error:
            self.status_label.text = "Live: {}".format(error)

    def load_latest_replay(self):
        if self.session.live_replay_path:
            self._load_replay_dialog_result(self.session.live_replay_path)

    def _load_replay_dialog_result(self, path):
        self.window.close_dialog()
        try:
            self.session.load_replay(path)
            self.timeline.set_limits(0, max(0, len(self.session.records) - 1))
            self.timeline.int_value = self.session.replay_index
            self.status_label.text = "Replay: {} frames".format(len(self.session.records))
            self.update_session(self.session)
        except (OSError, ValueError, json.JSONDecodeError) as error:
            self.status_label.text = "Replay: {}".format(error)

    def step_replay(self, amount):
        if self.session.mode != "replay":
            return
        self.session.step_replay(amount)
        self.timeline.int_value = self.session.replay_index
        self.update_session(self.session)

    def seek_replay(self, value):
        if self.session.mode == "replay" and self.session.records:
            self.session.replay_index = int(value)
            self.update_session(self.session)

    def toggle_replay(self):
        if not self.session.records:
            return
        self.replay_playing = not self.replay_playing
        self.replay_last_wall_s = time.monotonic()
        self.play_button.text = "Pause Replay" if self.replay_playing else "Play Replay"

    def _on_tick(self):
        changed = False
        while True:
            try:
                record = self.live_queue.get_nowait()
            except queue.Empty:
                break
            if record["type"] == "ERROR":
                self.status_label.text = "Live: {}".format(record["message"])
            else:
                self.session.apply_live_record(record)
                if record["type"] == "STATE" and self.session.live_finished:
                    self.status_label.text = "Live: {} (replay available)".format(
                        record.get("status", "finished"))
                changed = True
        if self.replay_playing and self.session.records:
            now = time.monotonic()
            elapsed = now - self.replay_last_wall_s
            self.replay_last_wall_s = now
            target_time = self.session.current_state["time_s"] + elapsed
            while (self.session.replay_index < len(self.session.records) - 1 and
                   self.session.records[self.session.replay_index + 1]["time_s"] <= target_time):
                self.session.replay_index += 1
                changed = True
            if self.session.replay_index == len(self.session.records) - 1:
                self.replay_playing = False
                self.play_button.text = "Play Replay"
        if changed:
            self.timeline.int_value = self.session.replay_index
            self.update_session(self.session)
        return True

    def _clear_dynamic_scene(self):
        for name in self._dynamic_names:
            self.scene_widget.scene.remove_geometry(name)
        self._dynamic_names.clear()

    def _add_geometry(self, name, geometry, material):
        self.scene_widget.scene.add_geometry(name, geometry, material)
        self._dynamic_names.add(name)

    def _add_mission_geometry(self, session):
        line_material = rendering.MaterialRecord()
        line_material.shader = "unlitLine"
        line_material.line_width = 2.0
        point_material = rendering.MaterialRecord()
        point_material.shader = "defaultUnlit"
        point_material.base_color = (*OBJECTIVE_COLOR, 1.0)

        if session.show_mission_route and session.final_target_m:
            route = session.waypoints + [session.final_target_m]
            if len(route) > 1:
                self._add_geometry(
                    "mission-route", line_set(route,
                                              [(index, index + 1)
                                               for index in range(len(route) - 1)],
                                              TARGET_COLOR),
                    line_material)
        if session.final_target_m:
            objective = o3d.geometry.TriangleMesh.create_sphere(radius=10.0)
            objective.translate(session.final_target_m)
            objective.compute_vertex_normals()
            self._add_geometry("target-objective", objective, point_material)

    def _add_state_geometry(self, state):
        entity_material = rendering.MaterialRecord()
        entity_material.shader = "defaultLit"
        line_material = rendering.MaterialRecord()
        line_material.shader = "unlitLine"
        line_material.line_width = 3.0
        for name, position_key, velocity_key, color in (
                ("pursuer", "pursuer_position_m", "pursuer_velocity_m_s",
                 PURSUER_COLOR),
                ("target", "target_position_m", "target_velocity_m_s",
                 TARGET_COLOR)):
            position = state.get(position_key)
            if position is None:
                continue
            mesh = o3d.geometry.TriangleMesh.create_sphere(radius=12.0)
            mesh.translate(position)
            mesh.compute_vertex_normals()
            entity_material.base_color = (*color, 1.0)
            self._add_geometry(name, mesh, entity_material)
            velocity = state.get(velocity_key, (0.0, 0.0, 0.0))
            end = tuple(value + component * .5
                        for value, component in zip(position, velocity))
            self._add_geometry(
                name + "-velocity", line_set((position, end), ((0, 1),), color),
                line_material)

    def run(self):
        gui.Application.instance.run()


def main():
    Open3DViewer().run()


if __name__ == "__main__":
    main()
