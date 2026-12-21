"""Pure, deterministic 3D waypoint-pursuit model."""
import json
import math
from dataclasses import dataclass

from controllers.base import Sensor
from controllers.rk4 import step as rk4_step
def distance(first, second):
    return math.sqrt(sum((a - b) ** 2 for a, b in zip(first, second)))


def advance_toward(position, destination, speed_m_s, dt_s):
    separation = distance(position, destination)
    if separation == 0.0:
        return destination
    travel = min(speed_m_s * dt_s, separation)
    return tuple(current + (target - current) * travel / separation
                 for current, target in zip(position, destination))


def add(first, second):
    return tuple(a + b for a, b in zip(first, second))


def subtract(first, second):
    return tuple(a - b for a, b in zip(first, second))


def scale(vector, factor):
    return tuple(value * factor for value in vector)


def normalize(vector):
    length = distance(vector, (0.0, 0.0, 0.0))
    return scale(vector, 1.0 / length) if length else (0.0, 0.0, 0.0)




@dataclass
class PursuerConfig:
    position_m: tuple
    speed_m_s: float
    max_accel_m_s2: float = 25.0
    max_slowdown_m_s2: float = 35.0


@dataclass
class TargetConfig:
    position_m: tuple
    speed_m_s: float
    waypoints: tuple
    final_target_m: tuple
    waypoint_radius_m: float
    max_accel_m_s2: float = 15.0
    max_slowdown_m_s2: float = 20.0


@dataclass
class Scenario:
    name: str
    dt_s: float
    max_time_s: float
    hit_radius_m: float
    pursuer: PursuerConfig
    target: TargetConfig

    @classmethod
    def from_file(cls, path):
        with open(path) as handle:
            raw = json.load(handle)
        pursuer = raw["pursuer"]
        target = raw["target"]
        return cls(
            raw["name"], float(raw["dt_s"]), float(raw["max_time_s"]),
            float(raw["hit_radius_m"]),
            PursuerConfig(tuple(map(float, pursuer["position_m"])),
                           float(pursuer["speed_m_s"])),
            TargetConfig(tuple(map(float, target["position_m"])),
                         float(target["speed_m_s"]),
                         tuple(tuple(map(float, point)) for point in target["waypoints"]),
                         tuple(map(float, target["final_target_m"])),
                         float(target["waypoint_radius_m"])))


@dataclass
class State:
    sequence: int
    time_s: float
    pursuer_position_m: tuple
    target_position_m: tuple
    pursuer_velocity_m_s: tuple = (0.0, 0.0, 0.0)
    target_velocity_m_s: tuple = (0.0, 0.0, 0.0)
    target_waypoint_index: int = 0
    status: str = "running"


class Simulation:
    def __init__(self, scenario):
        self.scenario = scenario
        first_target_point = (scenario.target.waypoints[0]
                              if scenario.target.waypoints
                              else scenario.target.final_target_m)
        target_direction = normalize(subtract(first_target_point,
                                              scenario.target.position_m))
        pursuer_direction = normalize(subtract(scenario.target.position_m,
                                                scenario.pursuer.position_m))
        self.state = State(
            0, 0.0, scenario.pursuer.position_m, scenario.target.position_m,
            scale(pursuer_direction, scenario.pursuer.speed_m_s),
            scale(target_direction, scenario.target.speed_m_s))

    def mission_points(self):
        return self.scenario.target.waypoints + (self.scenario.target.final_target_m,)

    @staticmethod
    def _guided_acceleration(position, velocity, destination, speed_m_s,
                             max_accel_m_s2, max_slowdown_m_s2, dt_s):
        desired_velocity = scale(normalize(subtract(destination, position)), speed_m_s)
        velocity_error = subtract(desired_velocity, velocity)
        error_size = distance(velocity_error, (0.0, 0.0, 0.0))
        current_speed = distance(velocity, (0.0, 0.0, 0.0))
        limit = max_accel_m_s2 if speed_m_s >= current_speed else max_slowdown_m_s2
        if error_size:
            velocity_error = scale(velocity_error, min(1.0, limit * dt_s / error_size))
        return scale(velocity_error, 1.0 / dt_s)

    def sensor(self):
        state = self.state
        pursuer = self.scenario.pursuer
        return Sensor(state.pursuer_position_m, state.pursuer_velocity_m_s,
                      state.target_position_m, state.target_velocity_m_s,
                      pursuer.speed_m_s, pursuer.max_accel_m_s2,
                      pursuer.max_slowdown_m_s2, self.scenario.dt_s)

    def step(self, pursuer_command=None):
        state = self.state
        if state.status != "running":
            return state
        target = self.scenario.target
        points = self.mission_points()
        index = state.target_waypoint_index
        target_position = state.target_position_m
        while index < len(points) - 1 and distance(target_position, points[index]) <= target.waypoint_radius_m:
            index += 1
        target_acceleration = self._guided_acceleration(
            target_position, state.target_velocity_m_s, points[index], target.speed_m_s,
            target.max_accel_m_s2, target.max_slowdown_m_s2, self.scenario.dt_s)
        target_position, target_velocity = rk4_step(
            target_position, state.target_velocity_m_s, target_acceleration, self.scenario.dt_s)
        pursuer_acceleration = (pursuer_command.acceleration_m_s2
                                if pursuer_command else self._guided_acceleration(
                                    state.pursuer_position_m, state.pursuer_velocity_m_s,
                                    target_position, self.scenario.pursuer.speed_m_s,
                                    self.scenario.pursuer.max_accel_m_s2,
                                    self.scenario.pursuer.max_slowdown_m_s2,
                                    self.scenario.dt_s))
        pursuer_position, pursuer_velocity = rk4_step(
            state.pursuer_position_m, state.pursuer_velocity_m_s,
            pursuer_acceleration, self.scenario.dt_s)
        next_state = State(state.sequence + 1, state.time_s + self.scenario.dt_s,
                           pursuer_position, target_position, pursuer_velocity,
                           target_velocity, index)
        if distance(pursuer_position, target_position) <= self.scenario.hit_radius_m:
            next_state.status = "intercepted"
        elif index == len(points) - 1 and distance(target_position, points[-1]) <= target.waypoint_radius_m:
            next_state.status = "target_arrived"
        elif next_state.time_s >= self.scenario.max_time_s:
            next_state.status = "timeout"
        self.state = next_state
        return next_state

    def state_record(self):
        state = self.state
        return {
            "type": "STATE",
            "sequence": state.sequence,
            "time_s": state.time_s,
            "pursuer_position_m": state.pursuer_position_m,
            "pursuer_velocity_m_s": state.pursuer_velocity_m_s,
            "target_position_m": state.target_position_m,
            "target_velocity_m_s": state.target_velocity_m_s,
            "target_waypoint_index": state.target_waypoint_index,
            "status": state.status
        }

    def mission_record(self):
        return {
            "type": "MISSION",
            "waypoints": self.scenario.target.waypoints,
            "final_target_m": self.scenario.target.final_target_m
        }
