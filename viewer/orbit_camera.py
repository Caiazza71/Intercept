"""UI-neutral orbit camera: focus point, distance, yaw, and pitch."""
import math


MIN_DISTANCE_M = 50.0
MAX_DISTANCE_M = 50000.0
MIN_PITCH_RAD = math.radians(2.0)
MAX_PITCH_RAD = math.radians(87.0)
PAN_SCALE = 0.7


class OrbitCamera:
    """Orbit a focus point. Drag deltas use window units: right and up positive."""

    def __init__(self, start_m, focus_m):
        self._start_m = tuple(start_m)
        self._start_focus_m = tuple(focus_m)
        self.reset()

    def reset(self):
        x, y, z = (a - b for a, b in zip(self._start_m, self._start_focus_m))
        self.focus_m = self._start_focus_m
        self.distance_m = math.sqrt(x * x + y * y + z * z)
        self.yaw_rad = math.atan2(y, x)
        self.pitch_rad = math.atan2(z, math.hypot(x, y))

    @property
    def position_m(self):
        horizontal = self.distance_m * math.cos(self.pitch_rad)
        x, y, z = self.focus_m
        return (x + horizontal * math.cos(self.yaw_rad),
                y + horizontal * math.sin(self.yaw_rad),
                z + self.distance_m * math.sin(self.pitch_rad))

    def orbit(self, delta_x, delta_y):
        self.yaw_rad -= delta_x * math.pi
        self.pitch_rad = max(MIN_PITCH_RAD, min(
            MAX_PITCH_RAD, self.pitch_rad + delta_y * math.pi / 2.0))

    def pan(self, delta_x, delta_y):
        """Move the ground with the drag, so the focus moves the other way."""
        scale = self.distance_m * PAN_SCALE
        sin_yaw, cos_yaw = math.sin(self.yaw_rad), math.cos(self.yaw_rad)
        x, y, z = self.focus_m
        self.focus_m = (x + (sin_yaw * delta_x + cos_yaw * delta_y) * scale,
                        y + (-cos_yaw * delta_x + sin_yaw * delta_y) * scale, z)

    def zoom(self, factor):
        self.distance_m = max(MIN_DISTANCE_M, min(
            MAX_DISTANCE_M, self.distance_m * factor))
