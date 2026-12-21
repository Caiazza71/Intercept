"""Viewer-first 3D sandbox with a dependency-free perspective camera."""
import csv
import json
import math
import os
import queue
import socket
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox
from simhost.replay import load_state_records
#import open3d as o3d



PURSUER_COLOR = "#f2bd4b"
TARGET_COLOR = "#e45745"
GRID_COLOR = "#23414c"


def clip_screen_line(x1, y1, x2, y2, width, height):
    """Clip a projected segment to the canvas, avoiding huge Tk coordinates."""
    left, right, top, bottom = 0.0, float(width), 0.0, float(height)

    def out_code(x, y):
        return ((1 if x < left else 2 if x > right else 0) |
                (4 if y < top else 8 if y > bottom else 0))

    first_code, second_code = out_code(x1, y1), out_code(x2, y2)
    while True:
        if not (first_code | second_code):
            return x1, y1, x2, y2
        if first_code & second_code:
            return None
        code = first_code or second_code
        if code & 4:
            x = x1 + (x2 - x1) * (top - y1) / (y2 - y1)
            y = top
        elif code & 8:
            x = x1 + (x2 - x1) * (bottom - y1) / (y2 - y1)
            y = bottom
        elif code & 2:
            y = y1 + (y2 - y1) * (right - x1) / (x2 - x1)
            x = right
        else:
            y = y1 + (y2 - y1) * (left - x1) / (x2 - x1)
            x = left
        if code == first_code:
            x1, y1, first_code = x, y, out_code(x, y)
        else:
            x2, y2, second_code = x, y, out_code(x, y)


class Camera3D:
    """Small perspective camera that projects x/y ground coordinates and z altitude."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.focus_x = 250.0
        self.focus_y = 175.0
        self.focus_z = 120.0
        self.yaw_rad = 0.72
        # Negative pitch places the camera above the x/y plane, looking down.
        self.pitch_rad = -math.pi / 6.0
        self.distance_m = 1500.0
        self.focal_length_px = 820.0

    def camera_space(self, x_m, y_m, z_m):
        dx = x_m - self.focus_x
        dy = y_m - self.focus_y
        dz = z_m - self.focus_z
        cos_yaw, sin_yaw = math.cos(self.yaw_rad), math.sin(self.yaw_rad)
        camera_x = cos_yaw * dx - sin_yaw * dy
        horizontal_depth = sin_yaw * dx + cos_yaw * dy
        cos_pitch, sin_pitch = math.cos(self.pitch_rad), math.sin(self.pitch_rad)
        camera_y = cos_pitch * dz - sin_pitch * horizontal_depth
        camera_depth = self.distance_m + sin_pitch * dz + cos_pitch * horizontal_depth
        return camera_x, camera_y, camera_depth

    def project_camera(self, camera_x, camera_y, camera_depth, width, height):
        if camera_depth <= 1.0:
            return None
        scale = self.focal_length_px / camera_depth
        return (width / 2.0 + camera_x * scale,
                height / 2.0 - camera_y * scale,
                scale)

    def project(self, x_m, y_m, z_m, width, height):
        return self.project_camera(*self.camera_space(x_m, y_m, z_m), width, height)

    def orbit(self, delta_x_px, delta_y_px):
        self.yaw_rad += delta_x_px * 0.008
        self.pitch_rad = max(-1.25, min(1.25, self.pitch_rad + delta_y_px * 0.008))

    def pan(self, delta_x_px, delta_y_px):
        scale = self.distance_m / self.focal_length_px
        cos_yaw, sin_yaw = math.cos(self.yaw_rad), math.sin(self.yaw_rad)
        self.focus_x -= (cos_yaw * delta_x_px - sin_yaw * delta_y_px) * scale
        self.focus_y -= (-sin_yaw * delta_x_px - cos_yaw * delta_y_px) * scale

    def dolly(self, factor):
        self.distance_m = max(100.0, min(10000.0, self.distance_m * factor))


def graph_series(records):
    """Extract 3D replay metrics for the standard-library Canvas graph window."""
    times = [record["time_s"] for record in records]
    magnitude = lambda vector: math.sqrt(sum(value * value for value in vector))
    pursuer_speed = [magnitude(record["pursuer_velocity_m_s"]) for record in records]
    target_speed = [magnitude(record["target_velocity_m_s"]) for record in records]
    separation = [magnitude(tuple(
        a - b for a, b in zip(record["pursuer_position_m"], record["target_position_m"])))
        for record in records]
    pursuer_altitude = [record["pursuer_position_m"][2] for record in records]
    target_altitude = [record["target_position_m"][2] for record in records]
    return (
        ("Speed", "m/s", times, (("Pursuer", pursuer_speed, PURSUER_COLOR),
                                 ("Target", target_speed, TARGET_COLOR))),
        ("Target range", "m", times, (("Separation", separation, "#55d6be"),)),
        ("Altitude", "m", times, (("Pursuer", pursuer_altitude, PURSUER_COLOR),
                                  ("Target", target_altitude, TARGET_COLOR))),
    )


class GraphWindow(tk.Toplevel):
    """Timeline-linked replay plots built entirely with Tk Canvas."""

    def __init__(self, parent, records, current_index):
        super().__init__(parent)
        self.title("ControlSim3D Replay Graphs")
        self.geometry("860x780")
        self.current_index = current_index
        self.canvases = []
        for title, unit, times, series in graph_series(records):
            canvas = tk.Canvas(self, bg="#10212b", height=235, highlightthickness=0)
            canvas.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)
            canvas.bind("<Configure>", lambda _event, c=canvas, t=title, u=unit,
                        x=times, s=series: self.draw_graph(c, t, u, x, s))
            self.canvases.append((canvas, title, unit, times, series))
        self.redraw()

    def set_current_index(self, index):
        self.current_index = index
        self.redraw()

    def redraw(self):
        for canvas, title, unit, times, series in self.canvases:
            self.draw_graph(canvas, title, unit, times, series)

    def draw_graph(self, canvas, title, unit, times, series):
        canvas.delete("all")
        if not times:
            return
        width, height = max(canvas.winfo_width(), 1), max(canvas.winfo_height(), 1)
        left, right, top, bottom = 58, 18, 30, 30
        values = [value for _label, values, _color in series for value in values]
        low, high = min(values), max(values)
        padding = max((high - low) * .08, .5 if high == low else 0.0)
        low, high = low - padding, high + padding
        start, end = times[0], times[-1]
        if start == end:
            end = start + 1.0
        plot_width, plot_height = max(width - left - right, 1), max(height - top - bottom, 1)
        x_at = lambda time_s: left + (time_s - start) / (end - start) * plot_width
        y_at = lambda value: top + (high - value) / (high - low) * plot_height
        axis_color = "#78909c"
        canvas.create_line(left, top, left, height - bottom, fill=axis_color)
        canvas.create_line(left, height - bottom, width - right, height - bottom, fill=axis_color)
        canvas.create_text(left, 9, anchor="nw", fill="#ecf0d8",
                           text="{} ({})".format(title, unit))
        canvas.create_text(left - 6, top, anchor="ne", fill="#a7bbc2", text="{:.2f}".format(high))
        canvas.create_text(left - 6, height - bottom, anchor="ne", fill="#a7bbc2",
                           text="{:.2f}".format(low))
        current_index = max(0, min(self.current_index, len(times) - 1))
        for series_index, (label, values_for_series, color) in enumerate(series):
            points = []
            for time_s, value in zip(times, values_for_series):
                points.extend((x_at(time_s), y_at(value)))
            if len(points) >= 4:
                canvas.create_line(*points, fill=color, width=2)
            canvas.create_text(width - right, top + series_index * 17, anchor="ne",
                               fill=color, text="{}: {:.2f} {}".format(
                                   label, values_for_series[current_index], unit))
        canvas.create_line(x_at(times[current_index]), top,
                           x_at(times[current_index]), height - bottom,
                           fill="#ecf0d8", dash=(3, 3))


class Viewer3D(tk.Tk):
    """A visual prototype; entities are static until the 3D host is introduced."""

    def __init__(self):
        super().__init__()
        self.title("ControlSim3D Viewer")
        self.geometry("1080x760")
        self.camera = Camera3D()
        self.drag_origin = None
        self.drag_mode = None
        self.live_queue = queue.Queue()
        self.live_socket = None
        self.live_state = None
        self.live_finished = False
        self.live_replay_path = None
        self.live_waypoints = None
        self.live_final_target = None
        self.ground_radars = []
        self.pursuer_seeker = None
        self.show_mission_route = True
        self.altitude_plane_m = None
        self.records = []
        self.replay_index = 0
        self.replay_playing = False
        self.replay_time_s = 0.0
        self.replay_last_wall_s = None
        self.replay_speed = tk.StringVar(value="1x")
        self.replay_state = None
        self.graph_window = None
        self.mode = None
        self.canvas = tk.Canvas(self, bg="#0b1c25", highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.controls = tk.Frame(self, bg="#e7ded0")
        self.controls.pack(fill=tk.X, before=self.canvas)
        self.timeline = None
        self.build_controls()
        self.reset_button = tk.Button(self, text="Reset view", command=self.reset_view)
        self.reset_button.place(relx=1.0, x=-4, y=42, anchor="ne")
        self.canvas.bind("<ButtonPress-1>", lambda event: self.start_drag(event, "orbit"))
        self.canvas.bind("<ButtonPress-3>", lambda event: self.start_drag(event, "pan"))
        self.canvas.bind("<B1-Motion>", self.drag)
        self.canvas.bind("<B3-Motion>", self.drag)
        self.canvas.bind("<ButtonRelease-1>", self.end_drag)
        self.canvas.bind("<ButtonRelease-3>", self.end_drag)
        self.canvas.bind("<MouseWheel>", self.zoom)
        self.canvas.bind("<Button-4>", lambda event: self.dolly(0.85))
        self.canvas.bind("<Button-5>", lambda event: self.dolly(1.18))
        self.canvas.bind("<Configure>", lambda event: self.redraw())
        self.bind("<KeyPress>", self.handle_keypress)
        self.after_idle(self.redraw)
        self.after(30, self.drain_live)
        self.after(40, self.replay_tick)

    def build_controls(self):
        for child in self.controls.winfo_children():
            child.destroy()
        if self.mode is None:
            tk.Button(self.controls, text="Live Mode", command=self.enter_live_mode).pack(
                side=tk.LEFT, padx=8, pady=5)
            tk.Button(self.controls, text="Replay Mode", command=self.select_replay_mode).pack(
                side=tk.LEFT, padx=3, pady=5)
        elif self.mode == "live":
            tk.Button(self.controls, text="Connect live", command=self.connect_live).pack(
                side=tk.LEFT, padx=8, pady=5)
            tk.Button(self.controls, text="Load scenario",
                      command=self.select_live_scenario).pack(side=tk.LEFT, padx=3, pady=5)
            if self.live_finished:
                tk.Button(self.controls, text="Enter Replay Mode",
                          command=lambda: self.enter_replay_mode(load_completed_run=True)).pack(
                              side=tk.LEFT, padx=3, pady=5)
            else:
                tk.Button(self.controls, text="Start", command=self.play_live).pack(
                    side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Exit Live", command=self.exit_mode).pack(
                side=tk.RIGHT, padx=8, pady=5)
        else:
            tk.Button(self.controls, text="Previous", command=lambda: self.step_replay(-1)).pack(
                side=tk.LEFT, padx=8, pady=5)
            tk.Button(self.controls, text="Next", command=lambda: self.step_replay(1)).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Play/Pause", command=self.toggle_replay).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Graphs", command=self.open_graphs).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.OptionMenu(self.controls, self.replay_speed, "0.25x", "0.5x", "1x", "2x", "4x").pack(
                side=tk.LEFT, padx=3)
            self.timeline = tk.Scale(self.controls, from_=0, to=0, orient=tk.HORIZONTAL,
                                     showvalue=False, length=180, command=self.seek_replay)
            self.timeline.pack(side=tk.LEFT, padx=5)
            tk.Button(self.controls, text="Exit Replay", command=self.exit_mode).pack(
                side=tk.RIGHT, padx=8, pady=5)
        tk.Label(self.controls,
                 text="Left drag / Arrows: orbit   Right drag / WASD: pan   Wheel: dolly   Space: start/pause",
                 bg="#e7ded0").pack(side=tk.LEFT, padx=12)

    def enter_live_mode(self):
        self.mode = "live"
        self.build_controls()

    def enter_replay_mode(self, load_completed_run=False):
        self.mode = "replay"
        self.replay_playing = False
        self.replay_state = None
        self.build_controls()
        if load_completed_run and self.live_replay_path:
            self.load_replay_csv(self.live_replay_path, seek_end=True)

    def select_replay_mode(self):
        path = filedialog.askopenfilename(filetypes=[("3D telemetry", "*.csv")])
        if not path:
            return
        self.enter_replay_mode()
        self.load_replay_csv(path)

    def exit_mode(self):
        self.replay_playing = False
        self.records = []
        self.replay_state = None
        self.live_state = None
        self.live_finished = False
        self.live_replay_path = None
        self.live_waypoints = None
        self.live_final_target = None
        self.ground_radars = []
        self.pursuer_seeker = None
        self.show_mission_route = True
        self.altitude_plane_m = None
        if self.live_socket:
            self.live_socket.close()
            self.live_socket = None
        self.mode = None
        self.camera.reset()
        self.build_controls()
        self.redraw()

    def reset_view(self):
        self.camera.reset()
        self.redraw()

    def connect_live(self):
        if self.mode != "live":
            return
        # A prior terminal run may have replaced Start with Replay. Reset the
        # mode before connecting so every new host begins in its paused state.
        self.live_finished = False
        self.live_replay_path = None
        self.build_controls()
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
            self.title("ControlSim3D Viewer - connect before playing")
            return
        try:
            self.live_socket.sendall(b"PLAY\n")
        except OSError as error:
            self.title("ControlSim3D Viewer - {}".format(error))

    def select_live_scenario(self):
        if not self.live_socket:
            self.title("ControlSim3D Viewer - connect before loading a scenario")
            return
        path = filedialog.askopenfilename(filetypes=[("Simulation scenario", "*.json")])
        if path:
            self.request_live_scenario(path)

    def request_live_scenario(self, path):
        try:
            self.live_socket.sendall(("LOAD_SCENARIO {}\n".format(path)).encode("utf-8"))
        except OSError as error:
            self.title("ControlSim3D Viewer - {}".format(error))

    def load_replay_csv(self, path, seek_end=False):
        try:
            if self.graph_window and self.graph_window.winfo_exists():
                self.graph_window.destroy()
                self.graph_window = None
            self.records = load_state_records(path)
            if not self.records:
                raise ValueError("CSV contains no telemetry rows")
            metadata_path = os.path.splitext(path)[0] + ".json"
            with open(metadata_path) as handle:
                metadata = json.load(handle)
            self.live_waypoints = [tuple(point) for point in metadata["target_waypoints"]]
            self.live_final_target = tuple(metadata["target_final_target_m"])
            self.ground_radars = metadata.get("ground_radars", [])
            self.pursuer_seeker = metadata.get("pursuer_seeker")
            self.show_mission_route = metadata.get("show_mission_route", True)
            self.altitude_plane_m = metadata.get("altitude_plane_m")
            self.replay_index = len(self.records) - 1 if seek_end else 0
            self.replay_time_s = 0.0
            self.timeline.configure(to=len(self.records) - 1)
            self.show_replay_record()
        except (OSError, csv.Error, KeyError, TypeError, ValueError) as error:
            messagebox.showerror("Could not open 3D telemetry", str(error))

    def show_replay_record(self):
        self.replay_state = self.records[self.replay_index]
        if not self.replay_playing:
            self.replay_time_s = self.replay_state["time_s"]
        if self.timeline:
            self.timeline.set(self.replay_index)
        if self.graph_window and self.graph_window.winfo_exists():
            self.graph_window.set_current_index(self.replay_index)
        self.redraw()

    def open_graphs(self):
        if not self.records:
            messagebox.showinfo("No replay loaded", "Select a replay CSV before viewing graphs.")
            return
        if self.graph_window and self.graph_window.winfo_exists():
            self.graph_window.set_current_index(self.replay_index)
            self.graph_window.lift()
            self.graph_window.focus_force()
        else:
            self.graph_window = GraphWindow(self, self.records, self.replay_index)

    def step_replay(self, amount):
        if not self.records:
            return
        self.replay_playing = False
        self.replay_index = max(0, min(len(self.records) - 1, self.replay_index + amount))
        self.show_replay_record()

    def seek_replay(self, value):
        if self.records:
            self.replay_index = max(0, min(len(self.records) - 1, int(float(value))))
            self.show_replay_record()

    def toggle_replay(self):
        if self.records:
            self.replay_playing = not self.replay_playing
            self.replay_last_wall_s = time.monotonic()

    def replay_tick(self):
        if self.replay_playing and self.records:
            now = time.monotonic()
            multiplier = float(self.replay_speed.get().rstrip("x"))
            self.replay_time_s += (now - self.replay_last_wall_s) * multiplier
            self.replay_last_wall_s = now
            previous_index = self.replay_index
            while (self.replay_index < len(self.records) - 1 and
                   self.records[self.replay_index + 1]["time_s"] <= self.replay_time_s):
                self.replay_index += 1
            if self.replay_index != previous_index:
                self.show_replay_record()
            if self.replay_index == len(self.records) - 1:
                self.replay_playing = False
        self.after(40, self.replay_tick)

    def drain_live(self):
        changed = False
        try:
            while True:
                record = self.live_queue.get_nowait()
                if record["type"] == "MISSION":
                    self.live_waypoints = [tuple(point) for point in record["waypoints"]]
                    self.live_final_target = tuple(record["final_target_m"])
                    self.ground_radars = record.get("ground_radars", [])
                    self.pursuer_seeker = record.get("pursuer_seeker")
                    self.show_mission_route = record.get("show_mission_route", True)
                    self.altitude_plane_m = record.get("altitude_plane_m")
                    changed = True
                elif record["type"] == "STATE":
                    self.live_state = record
                    if record["status"] != "running" and not self.live_finished:
                        self.live_finished = True
                        self.build_controls()
                    changed = True
                elif record["type"] == "RUN":
                    self.live_replay_path = record["telemetry_csv"]
                elif record["type"] == "ERROR":
                    self.title("ControlSim3D Viewer - {}".format(record["message"]))
        except queue.Empty:
            pass
        if changed:
            self.redraw()
        self.after(30, self.drain_live)

    def start_drag(self, event, mode):
        self.drag_origin = (event.x, event.y)
        self.drag_mode = mode

    def handle_keypress(self, event):
        key = event.keysym.lower()
        pan_step = 24
        orbit_step = 10
        pan_moves = {
            "w": (0, pan_step),
            "s": (0, -pan_step),
            "a": (pan_step, 0),
            "d": (-pan_step, 0),
        }
        orbit_moves = {
            "left": (-orbit_step, 0),
            "right": (orbit_step, 0),
            "up": (0, -orbit_step),
            "down": (0, orbit_step),
        }
        if key in pan_moves:
            self.camera.pan(*pan_moves[key])
            self.redraw()
        elif key in orbit_moves:
            self.camera.orbit(*orbit_moves[key])
            self.redraw()
        elif key == "space":
            if self.mode == "live" and not self.live_finished:
                self.play_live()
            elif self.mode == "replay":
                self.toggle_replay()

    def end_drag(self, _event):
        self.drag_origin = None
        self.drag_mode = None

    def drag(self, event):
        if not self.drag_origin:
            return
        old_x, old_y = self.drag_origin
        if self.drag_mode == "orbit":
            self.camera.orbit(event.x - old_x, event.y - old_y)
        else:
            self.camera.pan(event.x - old_x, event.y - old_y)
        self.drag_origin = (event.x, event.y)
        self.redraw()

    def zoom(self, event):
        self.dolly(0.85 if event.delta > 0 else 1.18)

    def dolly(self, factor):
        self.camera.dolly(factor)
        self.redraw()

    def point(self, x_m, y_m, z_m):
        return self.camera.project(x_m, y_m, z_m,
                                   max(self.canvas.winfo_width(), 1),
                                   max(self.canvas.winfo_height(), 1))

    def draw_line_3d(self, start, end, **options):
        width, height = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        camera_start = self.camera.camera_space(*start)
        camera_end = self.camera.camera_space(*end)
        near_depth = 1.0
        if camera_start[2] <= near_depth and camera_end[2] <= near_depth:
            return
        if camera_start[2] <= near_depth or camera_end[2] <= near_depth:
            ratio = ((near_depth - camera_start[2]) /
                     (camera_end[2] - camera_start[2]))
            clipped = tuple(a + (b - a) * ratio for a, b in zip(camera_start, camera_end))
            if camera_start[2] <= near_depth:
                camera_start = clipped
            else:
                camera_end = clipped
        projected_start = self.camera.project_camera(*camera_start, width, height)
        projected_end = self.camera.project_camera(*camera_end, width, height)
        if projected_start and projected_end:
            clipped = clip_screen_line(projected_start[0], projected_start[1],
                                       projected_end[0], projected_end[1], width, height)
            if clipped:
                self.canvas.create_line(*clipped, **options)

    def draw_ground_line(self, start, end, **options):
        """Project reference-grid lines through the horizon instead of dropping them."""
        width, height = max(self.canvas.winfo_width(), 1), max(self.canvas.winfo_height(), 1)
        first = self.camera.camera_space(*start)
        second = self.camera.camera_space(*end)
        # This applies only to the visual ground reference.  Objects still use
        # normal near-plane clipping in draw_line_3d.
        first = first[:2] + (max(first[2], 10.0),)
        second = second[:2] + (max(second[2], 10.0),)
        projected_first = self.camera.project_camera(*first, width, height)
        projected_second = self.camera.project_camera(*second, width, height)
        clipped = clip_screen_line(projected_first[0], projected_first[1],
                                   projected_second[0], projected_second[1],
                                   width, height)
        if clipped:
            self.canvas.create_line(*clipped, **options)

    def draw_ground_grid(self):
        """Draw a fixed 1000 m by 1000 m ground plane at 50 m intervals."""
        for coordinate in range(0, 1001, 50):
            self.draw_line_3d((coordinate, 0, 0), (coordinate, 1000, 0),
                              fill=GRID_COLOR)
            self.draw_line_3d((0, coordinate, 0), (1000, coordinate, 0),
                              fill=GRID_COLOR)
        self.draw_line_3d((0, 0, 0), (1000, 0, 0), fill="#5d8b99", width=2)
        self.draw_line_3d((0, 0, 0), (0, 1000, 0), fill="#5d8b99", width=2)
        for label, point in (("X", (1000, 0, 0)), ("Y", (0, 1000, 0)),
                             ("0, 0", (0, 0, 0))):
            projected = self.point(*point)
            if projected:
                self.canvas.create_text(projected[0] + 8, projected[1] - 8,
                                        anchor="sw", fill="#a7bbc2", text=label)

    def draw_entity(self, name, position, color):
        ground = (position[0], position[1], 0)
        projected = self.point(*position)
        projected_ground = self.point(*ground)
        if not projected:
            return
        if projected_ground:
            self.canvas.create_line(projected[0], projected[1], projected_ground[0],
                                    projected_ground[1], fill=color, dash=(3, 3))
        size = max(6.0, min(16.0, 10.0 * projected[2]))
        x, y = projected[0], projected[1]
        self.canvas.create_polygon(x, y - size, x + size, y, x, y + size, x - size, y,
                                   fill=color, outline="#ffffff")
        self.canvas.create_text(x + size + 6, y - size - 4, anchor="sw",
                                fill=color, text=name)

    def draw_velocity(self, position, velocity, color):
        self.draw_line_3d(position, tuple(
            coordinate + component * .5
            for coordinate, component in zip(position, velocity)),
            fill=color, width=2, arrow=tk.LAST)

    def draw_pursuer_aim(self, pursuer, aim_point):
        self.draw_line_3d(pursuer, aim_point, fill=PURSUER_COLOR, width=2, dash=(4, 4))
        projected = self.point(*aim_point)
        if projected:
            x, y = projected[:2]
            self.canvas.create_rectangle(x - 6, y - 6, x + 6, y + 6,
                                         outline=PURSUER_COLOR, dash=(2, 2))
            self.canvas.create_text(x + 9, y - 9, anchor="sw",
                                    fill=PURSUER_COLOR, text="Aim")

    def draw_seeker_cone(self, position, velocity, seeker):
        speed = math.sqrt(sum(value * value for value in velocity))
        if not speed:
            return
        axis = tuple(value / speed for value in velocity)
        range_m = seeker["range_m"]
        # Show the full field of regard: optical half-angle plus gimbal slew.
        half_angle = math.radians(
            seeker["field_of_view_deg"] / 2.0 + seeker.get("slew_limit_deg", 0.0))
        ring_radius = range_m * math.tan(half_angle)
        reference = (0.0, 0.0, 1.0) if abs(axis[2]) < .9 else (0.0, 1.0, 0.0)
        first_basis = (
            axis[1] * reference[2] - axis[2] * reference[1],
            axis[2] * reference[0] - axis[0] * reference[2],
            axis[0] * reference[1] - axis[1] * reference[0],
        )
        basis_length = math.sqrt(sum(value * value for value in first_basis))
        first_basis = tuple(value / basis_length for value in first_basis)
        second_basis = (
            axis[1] * first_basis[2] - axis[2] * first_basis[1],
            axis[2] * first_basis[0] - axis[0] * first_basis[2],
            axis[0] * first_basis[1] - axis[1] * first_basis[0],
        )
        center = tuple(position_value + axis_value * range_m
                       for position_value, axis_value in zip(position, axis))
        points = 20
        ring = []
        for index in range(points):
            angle = 2.0 * math.pi * index / points
            ring.append(tuple(center_value + ring_radius * (
                math.cos(angle) * first_value + math.sin(angle) * second_value)
                for center_value, first_value, second_value in zip(
                    center, first_basis, second_basis)))
        for index, current in enumerate(ring):
            self.draw_line_3d(current, ring[(index + 1) % points],
                              fill=PURSUER_COLOR, dash=(2, 5))
            if index % 5 == 0:
                self.draw_line_3d(position, current, fill=PURSUER_COLOR, dash=(2, 5))

    def draw_ground_radar(self, radar):
        center = tuple(radar["position_m"])
        radius = radar["range_m"]
        color = "#55d6be"
        points = 24
        circles = (
            lambda angle: (center[0] + radius * math.cos(angle),
                           center[1] + radius * math.sin(angle), center[2]),
            lambda angle: (center[0] + radius * math.cos(angle), center[1],
                           center[2] + radius * math.sin(angle)),
            lambda angle: (center[0], center[1] + radius * math.cos(angle),
                           center[2] + radius * math.sin(angle)),
        )
        for circle in circles:
            previous = circle(0.0)
            for index in range(1, points + 1):
                current = circle(2.0 * math.pi * index / points)
                # The ground scene currently represents the positive x/y/z
                # octant, so omit range-sphere segments outside that volume.
                if all(value >= 0.0 for value in previous + current):
                    self.draw_line_3d(previous, current, fill=color, dash=(2, 5))
                previous = current
        projected = self.point(*center)
        if projected:
            self.canvas.create_text(projected[0] + 8, projected[1] - 8,
                                    anchor="sw", fill=color,
                                    text="{} ({:.0f}m)".format(
                                        radar["source_id"], radius))

    def draw_mission(self, route):
        for start, end in zip(route, route[1:]):
            self.draw_line_3d(start, end, fill=TARGET_COLOR, width=2, dash=(6, 4))
        for index, waypoint in enumerate(route[:-1], 1):
            projected = self.point(*waypoint)
            if projected:
                x, y = projected[:2]
                self.canvas.create_rectangle(x - 5, y - 5, x + 5, y + 5,
                                             outline=TARGET_COLOR, width=2)
                self.canvas.create_text(x + 8, y - 8, anchor="sw",
                                        fill=TARGET_COLOR, text="W{}".format(index))
        self.draw_target_goal(route[-1])

    def draw_target_goal(self, target_point):
        final = self.point(*target_point)
        if final:
            x, y = final[:2]
            self.canvas.create_rectangle(x - 7, y - 7, x + 7, y + 7,
                                         outline=TARGET_COLOR, width=2)
            self.canvas.create_text(x + 10, y - 10, anchor="sw",
                                    fill=TARGET_COLOR, text="Target objective")

    def draw_altitude_plane(self, altitude_m):
        corners = ((0, 0, altitude_m), (1000, 0, altitude_m),
                   (1000, 1000, altitude_m), (0, 1000, altitude_m))
        projected = [self.point(*corner) for corner in corners]
        if all(projected):
            self.canvas.create_polygon(
                *(coordinate for point in projected for coordinate in point[:2]),
                fill="#e45745", outline="#e45745", stipple="gray25")
        for start, end in zip(corners, corners[1:] + corners[:1]):
            self.draw_line_3d(start, end, fill=TARGET_COLOR, width=2)
        label = self.point(0, 0, altitude_m)
        if label:
            self.canvas.create_text(label[0] + 8, label[1] - 8, anchor="sw",
                                    fill=TARGET_COLOR,
                                    text="Top-down altitude ({:.0f}m)".format(altitude_m))

    def redraw(self):
        self.canvas.delete("all")
        self.draw_ground_grid()
        route = ()
        pursuer = target = None
        if self.show_mission_route and self.live_waypoints is not None:
            route = tuple(self.live_waypoints + [self.live_final_target])
        state = self.replay_state or self.live_state
        if state is not None:
            pursuer = tuple(state["pursuer_position_m"])
            target = tuple(state["target_position_m"])
        if route:
            self.draw_mission(route)
        elif self.live_final_target is not None:
            self.draw_target_goal(self.live_final_target)
        if self.altitude_plane_m is not None:
            self.draw_altitude_plane(self.altitude_plane_m)
        for radar in self.ground_radars:
            self.draw_ground_radar(radar)
        if state is not None:
            self.draw_entity("Pursuer", pursuer, PURSUER_COLOR)
            self.draw_entity("Target", target, TARGET_COLOR)
        if state is not None:
            self.draw_velocity(pursuer, tuple(state["pursuer_velocity_m_s"]), "#55d6be")
            self.draw_velocity(target, tuple(state["target_velocity_m_s"]), "#ef8f72")
            if self.pursuer_seeker:
                self.draw_seeker_cone(
                    pursuer, tuple(state.get("pursuer_seeker_boresight_m") or
                                    state["pursuer_velocity_m_s"]), self.pursuer_seeker)
            if state.get("pursuer_aim_point_m"):
                self.draw_pursuer_aim(pursuer, tuple(state["pursuer_aim_point_m"]))
        self.canvas.create_text(14, 14, anchor="nw", fill="#ecf0d8",
                                text="ControlSim3D | x/y ground plane | z altitude")
        if state is not None:
            self.canvas.create_text(14, 34, anchor="nw", fill="#a7bbc2",
                                    text="{} seq {} | t {:.2f}s | {}".format(
                                        "Replay" if self.replay_state else "Live",
                                        state["sequence"], state["time_s"], state["status"]))


def main():
    # Keep the legacy classes importable while the module entry point now
    # launches the native Open3D viewer.
    Viewer3D().mainloop()  # Legacy Tk viewer development switch.
    # from viewer.open3d_live import main as open3d_main
    # open3d_main()


if __name__ == "__main__":
    main()
