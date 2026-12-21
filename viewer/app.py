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
        self.live_diagnostic = None
        self.health_sources = []
        self.live_diagnostic = None
        self.health_sources = []
        self.live_waypoints = None
        self.live_final_target = None
        self.records = []
        self.replay_index = 0
        self.replay_playing = False
        self.replay_time_s = 0.0
        self.replay_last_wall_s = None
        self.replay_speed = tk.StringVar(value="1x")
        self.replay_state = None
        self.replay_diagnostic = None
        self.replay_health_sources = []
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
        self.after_idle(self.redraw)
        self.after(30, self.drain_live)
        self.after(40, self.replay_tick)

    def build_controls(self):
        for child in self.controls.winfo_children():
            child.destroy()
        if self.mode is None:
            tk.Button(self.controls, text="Live Mode", command=self.enter_live_mode).pack(
                side=tk.LEFT, padx=8, pady=5)
            tk.Button(self.controls, text="Replay Mode", command=self.enter_replay_mode).pack(
                side=tk.LEFT, padx=3, pady=5)
        elif self.mode == "live":
            tk.Button(self.controls, text="Connect live", command=self.connect_live).pack(
                side=tk.LEFT, padx=8, pady=5)
            if self.live_finished:
                tk.Button(self.controls, text="Enter Replay Mode",
                          command=self.enter_replay_mode).pack(side=tk.LEFT, padx=3, pady=5)
            else:
                tk.Button(self.controls, text="Start", command=self.play_live).pack(
                    side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Exit Live", command=self.exit_mode).pack(
                side=tk.RIGHT, padx=8, pady=5)
        else:
            tk.Button(self.controls, text="Open CSV", command=self.open_csv).pack(
                side=tk.LEFT, padx=8, pady=5)
            tk.Button(self.controls, text="Previous", command=lambda: self.step_replay(-1)).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Next", command=lambda: self.step_replay(1)).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.Button(self.controls, text="Play/Pause", command=self.toggle_replay).pack(
                side=tk.LEFT, padx=3, pady=5)
            tk.OptionMenu(self.controls, self.replay_speed, "0.25x", "0.5x", "1x", "2x", "4x").pack(
                side=tk.LEFT, padx=3)
            self.timeline = tk.Scale(self.controls, from_=0, to=0, orient=tk.HORIZONTAL,
                                     showvalue=False, length=180, command=self.seek_replay)
            self.timeline.pack(side=tk.LEFT, padx=5)
            tk.Button(self.controls, text="Exit Replay", command=self.exit_mode).pack(
                side=tk.RIGHT, padx=8, pady=5)
        tk.Label(self.controls, text="Left drag: orbit   Right drag: pan   Wheel: dolly",
                 bg="#e7ded0").pack(side=tk.LEFT, padx=12)

    def enter_live_mode(self):
        self.mode = "live"
        self.build_controls()

    def enter_replay_mode(self):
        self.mode = "replay"
        self.replay_playing = False
        self.replay_state = None
        self.replay_diagnostic = None
        self.replay_health_sources = []
        self.build_controls()

    def exit_mode(self):
        self.replay_playing = False
        self.records = []
        self.replay_state = None
        self.live_state = None
        self.live_finished = False
        self.live_waypoints = None
        self.live_final_target = None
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

    def open_csv(self):
        if self.mode != "replay":
            return
        path = filedialog.askopenfilename(filetypes=[("3D telemetry", "*.csv")])
        if not path:
            return
        try:
            with open(path, newline="") as handle:
                self.records = list(csv.DictReader(handle))
            if not self.records:
                raise ValueError("CSV contains no telemetry rows")
            metadata_path = os.path.splitext(path)[0] + ".json"
            with open(metadata_path) as handle:
                metadata = json.load(handle)
            self.live_waypoints = [tuple(point) for point in metadata["target_waypoints"]]
            self.live_final_target = tuple(metadata["target_final_target_m"])
            self.replay_index = 0
            self.replay_time_s = 0.0
            self.timeline.configure(to=len(self.records) - 1)
            self.show_replay_record()
        except (OSError, csv.Error, KeyError, TypeError, ValueError) as error:
            messagebox.showerror("Could not open 3D telemetry", str(error))

    def show_replay_record(self):
        row = self.records[self.replay_index]
        self.replay_state = {
            "sequence": row["sequence"], "time_s": float(row["time_s"]),
            "pursuer_position_m": tuple(float(row[key]) for key in
                                        ("pursuer_x_m", "pursuer_y_m", "pursuer_z_m")),
            "pursuer_velocity_m_s": tuple(float(row[key]) for key in
                                        ("pursuer_vx_m_s", "pursuer_vy_m_s", "pursuer_vz_m_s")),
            "target_position_m": tuple(float(row[key]) for key in
                                      ("target_x_m", "target_y_m", "target_z_m")),
            "target_velocity_m_s": tuple(float(row[key]) for key in
                                      ("target_vx_m_s", "target_vy_m_s", "target_vz_m_s")),
            "status": row["status"],
        }
        self.replay_diagnostic = json.loads(row.get("diagnostic_json") or "null")
        health = json.loads(row.get("health_json") or "null")
        self.replay_health_sources = health["sources"] if health else []
        if not self.replay_playing:
            self.replay_time_s = self.replay_state["time_s"]
        if self.timeline:
            self.timeline.set(self.replay_index)
        self.redraw()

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
                   float(self.records[self.replay_index + 1]["time_s"]) <= self.replay_time_s):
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
                    changed = True
                elif record["type"] == "STATE":
                    self.live_state = record
                    if record["status"] != "running" and not self.live_finished:
                        self.live_finished = True
                        self.build_controls()
                    changed = True
                elif record["type"] == "DIAGNOSTIC":
                    self.live_diagnostic = record
                    changed = True
                elif record["type"] == "HEALTH":
                    self.health_sources = record["sources"]
                    changed = True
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

    def draw_health_panel(self, sources):
        if not sources:
            return
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        colors = {"green": "#55d6be", "amber": "#f2bd4b", "red": "#e45745", "gray": "#78909c"}
        left, top = width - 190, height - 26 - len(sources) * 20
        self.canvas.create_rectangle(left - 8, top - 8, width - 12, height - 12,
                                     fill="#10212b", outline="#35535f")
        self.canvas.create_text(left, top, anchor="nw", fill="#ecf0d8", text="Sensor Health")
        for index, source in enumerate(sources):
            y = top + 20 + index * 20
            color = colors[source["status"]]
            self.canvas.create_oval(left, y, left + 9, y + 9, fill=color, outline="")
            self.canvas.create_text(left + 15, y + 4, anchor="w", fill="#d7e4e7",
                                    text=source["source_id"])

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
        final = self.point(*route[-1])
        if final:
            x, y = final[:2]
            self.canvas.create_rectangle(x - 7, y - 7, x + 7, y + 7,
                                         outline=TARGET_COLOR, width=2)
            self.canvas.create_text(x + 10, y - 10, anchor="sw",
                                    fill=TARGET_COLOR, text="Target")

    def redraw(self):
        self.canvas.delete("all")
        self.draw_ground_grid()
        route = ()
        pursuer = target = None
        if self.live_waypoints is not None:
            route = tuple(self.live_waypoints + [self.live_final_target])
        state = self.replay_state or self.live_state
        if state is not None:
            pursuer = tuple(state["pursuer_position_m"])
            target = tuple(state["target_position_m"])
        if route:
            self.draw_mission(route)
        if state is not None:
            self.draw_entity("Pursuer", pursuer, PURSUER_COLOR)
            self.draw_entity("Target", target, TARGET_COLOR)
        if state is not None:
            self.draw_velocity(pursuer, tuple(state["pursuer_velocity_m_s"]), "#55d6be")
            self.draw_velocity(target, tuple(state["target_velocity_m_s"]), "#ef8f72")
        diagnostic = self.replay_diagnostic if self.replay_state else self.live_diagnostic
        if diagnostic and state is not None:
            point = tuple(diagnostic["intercept_point_m"])
            self.draw_line_3d(pursuer, point, fill=PURSUER_COLOR, width=2, dash=(4, 4))
            projected = self.point(*point)
            if projected:
                x, y = projected[:2]
                self.canvas.create_rectangle(x - 6, y - 6, x + 6, y + 6,
                                             outline=PURSUER_COLOR, dash=(2, 2))
        self.canvas.create_text(14, 14, anchor="nw", fill="#ecf0d8",
                                text="ControlSim3D | x/y ground plane | z altitude")
        if state is not None:
            self.canvas.create_text(14, 34, anchor="nw", fill="#a7bbc2",
                                    text="{} seq {} | t {:.2f}s | {}".format(
                                        "Replay" if self.replay_state else "Live",
                                        state["sequence"], state["time_s"], state["status"]))
        self.draw_health_panel(self.replay_health_sources if self.replay_state else
                               self.health_sources)


def main():
    Viewer3D().mainloop()


if __name__ == "__main__":
    main()
