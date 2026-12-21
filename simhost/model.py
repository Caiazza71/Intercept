"""Pure, deterministic 3D waypoint-pursuit model."""
import json
import math
import secrets
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from controllers.rk4 import step as rk4_step
from entities.base import EntityState, StepContext, WorldEvent
from entities.pursuer import PursuerEntity
from entities.target import TargetEntity
from simhost.sensor_network import AttachedRangeSensor, ExternalRangeSensor, SensorNetwork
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
    seeker_range_m: float = 300.0
    seeker_fov_deg: float = 360.0
    seeker_slew_deg: float = 0.0
    launch_on_detection: bool = True
    controller_name: str = "rk4"
    entity_id: str = "pursuer"
    title: str = "Pursuer"
    designation: str = "friendly"
    controller_parameters: dict = None


@dataclass
class TargetConfig:
    position_m: tuple
    speed_m_s: float
    waypoints: tuple
    final_target_m: tuple
    waypoint_radius_m: float = 15.0
    max_accel_m_s2: float = 15.0
    max_slowdown_m_s2: float = 20.0
    controller_name: str = "waypoint"
    entity_id: str = "target"
    title: str = "Target"
    designation: str = "foe"
    random_waypoint_count: int = 3
    random_waypoint_spread_m: float = 150.0
    random_waypoint_seed: int = 0
    flight_pathing: dict = None
    controller_parameters: dict = None


@dataclass
class GroundRadarConfig:
    source_id: str
    position_m: tuple
    range_m: float
    position_noise_std_m: float = 8.0
    velocity_noise_std_m_s: float = 1.5
    latency_s: float = .015
    seed: int = 0


@dataclass
class Scenario:
    name: str
    dt_s: float
    max_time_s: float
    hit_radius_m: float
    pursuer: PursuerConfig
    target: TargetConfig
    ground_radars: tuple = ()
    seed: int = 0

    @classmethod
    def from_file(cls, path):
        with open(path) as handle:
            raw = json.load(handle)
        pursuer = next(entity for entity in raw["entities"]
                       if entity["program"] == "pursuer")
        target = next(entity for entity in raw["entities"]
                      if entity["program"] == "target")
        radars = raw.get("sensors", {}).get("static", ())
        seeker = next((sensor for sensor in pursuer.get("sensors", ())
                       if sensor["type"] == "seeker"), {})
        configured_seed = int(raw.get("seed", 0))
        # Zero explicitly requests a unique run seed; preserve the resolved
        # value in telemetry so the run can be reproduced later.
        seed = configured_seed or secrets.randbits(63)
        def controller_spec(entity, default_type):
            value = entity.get("controller", default_type)
            if not isinstance(value, dict) or "type" not in value:
                raise ValueError(
                    "entity {!r} must define controller.type and controller.parameters".format(
                        entity.get("id", entity["program"])))
            parameters = value.get("parameters", {})
            if not isinstance(parameters, dict):
                raise ValueError("controller.parameters must be an object")
            return value["type"], dict(parameters)

        pursuer_controller, pursuer_parameters = controller_spec(pursuer, "rk4")
        target_controller, target_parameters = controller_spec(target, "waypoint")
        with open(Path(__file__).parent.parent / "config" / "flight-pathing.json") as handle:
            flight_pathing_profiles = json.load(handle)
        flight_pathing_profile = target_parameters.get(
            "flight_pathing_profile", "direct-path")
        flight_pathing = flight_pathing_profiles.get(flight_pathing_profile)
        if flight_pathing is None:
            raise ValueError("unknown flight-pathing profile: {}".format(
                flight_pathing_profile))
        pursuer_profile = pursuer_parameters.get("flight_pathing_profile")
        if pursuer_profile:
            try:
                pursuer_parameters["flight_pathing"] = flight_pathing_profiles[pursuer_profile]
            except KeyError as error:
                raise ValueError("unknown flight-pathing profile: {}".format(
                    pursuer_profile)) from error
        return cls(
            raw["name"], float(raw["dt_s"]), float(raw["max_time_s"]),
            float(raw["hit_radius_m"]),
            PursuerConfig(tuple(map(float, pursuer["position_m"])),
                           float(pursuer["speed_m_s"]),
                           float(pursuer.get("max_accel_m_s2", 25.0)),
                           float(pursuer.get("max_slowdown_m_s2", 35.0)),
                           float(seeker.get("range_m", 300.0)),
                           float(seeker.get("field_of_view_deg", 360.0)),
                           float(seeker.get("slew_limit_deg", 0.0)),
                           bool(pursuer.get("launch_on_detection", True)),
                           pursuer_controller, pursuer.get("id", "pursuer"),
                           pursuer.get("title", "Pursuer"), pursuer.get("designation", "friendly"),
                           pursuer_parameters),
            TargetConfig(tuple(map(float, target["position_m"])),
                         float(target["speed_m_s"]),
                         tuple(tuple(map(float, point))
                               for point in target_parameters.get("waypoints", ())),
                         tuple(map(float, target["final_target_m"])),
                         float(target_parameters.get("waypoint_radius_m", 15.0)),
                         float(target.get("max_accel_m_s2", 15.0)),
                         float(target.get("max_slowdown_m_s2", 20.0)),
                         target_controller, target.get("id", "target"),
                         target.get("title", "Target"), target.get("designation", "foe"),
                         int(target_parameters.get("random_waypoint_count", 3)),
                         float(target_parameters.get("random_waypoint_spread_m", 150.0)),
                         seed, flight_pathing, target_parameters),
            tuple(GroundRadarConfig(
                radar["source_id"], tuple(map(float, radar["position_m"])),
                float(radar["range_m"]),
                float(radar.get("position_noise_std_m", 8.0)),
                float(radar.get("velocity_noise_std_m_s", 1.5)),
                float(radar.get("latency_s", .015)),
                seed)
                for radar in radars),
            seed)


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
    pursuer_aim_point_m: tuple = None
    pursuer_seeker_boresight_m: tuple = None


class World:
    """Core tick orchestrator for independently implemented entities."""

    def __init__(self, scenario, controller=None, sensor_network=None):
        from controllers import create_controller
        self.scenario = scenario
        first_target_point = (scenario.target.waypoints[0]
                              if scenario.target.waypoints
                              else scenario.target.final_target_m)
        target_direction = normalize(subtract(first_target_point,
                                              scenario.target.position_m))
        pursuer_direction = normalize(subtract(scenario.target.position_m,
                                                scenario.pursuer.position_m))
        initial_pursuer_velocity = (
            (0.0, 0.0, 0.0) if scenario.pursuer.launch_on_detection else
            scale(pursuer_direction, scenario.pursuer.speed_m_s))
        self.state = State(
            0, 0.0, scenario.pursuer.position_m, scenario.target.position_m,
            initial_pursuer_velocity,
            scale(target_direction, scenario.target.speed_m_s))
        self.target_entity = TargetEntity(scenario.target)
        self.pursuer_entity = PursuerEntity(
            scenario.pursuer,
            controller or create_controller(scenario.pursuer.controller_name,
                                            scenario.pursuer.controller_parameters))
        # The default preserves current behavior while establishing the
        # observation boundary: the seeker has unrestricted deterministic range.
        self.sensor_network = sensor_network or SensorNetwork((
            AttachedRangeSensor("local-seeker", "pursuer",
                                scenario.pursuer.seeker_range_m,
                                scenario.pursuer.seeker_fov_deg,
                                scenario.pursuer.seeker_slew_deg),
            *(ExternalRangeSensor(
                radar.source_id, radar.position_m, radar.range_m,
                radar.position_noise_std_m, radar.velocity_noise_std_m_s,
                radar.latency_s, radar.seed)
              for radar in scenario.ground_radars),
        ))
        self.last_events = ()

    def mission_points(self):
        return self.target_entity.points

    def display_mission_waypoints(self):
        return (self.target_entity.points[:-1]
                if self.target_entity.show_mission_route else ())

    def world_snapshot(self):
        """Expose an immutable, point-in-time view for future entity programs."""
        state = self.state
        return MappingProxyType({
            "pursuer": EntityState(
                "pursuer", "pursuer", state.pursuer_position_m,
                state.pursuer_velocity_m_s, {"designation": self.scenario.pursuer.designation}),
            "target": EntityState(
                "target", "target", state.target_position_m,
                state.target_velocity_m_s,
                {"waypoint_index": state.target_waypoint_index,
                 "designation": self.scenario.target.designation}),
        })

    def step_context(self, gravity_m_s2=(0.0, 0.0, 0.0), world_snapshot=None,
                     external_inputs=None):
        """Build the common immutable input planned for all entity programs."""
        state = self.state
        return StepContext(state.sequence, state.time_s, self.scenario.dt_s,
                           gravity_m_s2, world_snapshot or self.world_snapshot(),
                           MappingProxyType(dict(external_inputs or {})))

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

    def step(self):
        """Run one world tick from a single immutable snapshot, then commit."""
        state = self.state
        if state.status != "running":
            return state
        points = self.mission_points()
        snapshot = self.world_snapshot()
        observations = self.sensor_network.observe(
            snapshot, ("pursuer",), state.time_s)
        target_result = self.target_entity.step(
            self.step_context(world_snapshot=snapshot))
        target_position = target_result.next_state.position_m
        target_velocity = target_result.next_state.velocity_m_s
        index = target_result.next_state.attributes["waypoint_index"]
        pursuer_result = self.pursuer_entity.step(self.step_context(
            world_snapshot=snapshot,
            external_inputs={"observation_frame": observations["pursuer"]}))
        pursuer_position = pursuer_result.next_state.position_m
        pursuer_velocity = pursuer_result.next_state.velocity_m_s
        next_state = State(state.sequence + 1, state.time_s + self.scenario.dt_s,
                           pursuer_position, target_position, pursuer_velocity,
                           target_velocity, index,
                           pursuer_aim_point_m=pursuer_result.diagnostics["aim_point_m"],
                           pursuer_seeker_boresight_m=observations["pursuer"].seeker_boresight)
        events = list(target_result.events) + list(pursuer_result.events)
        if distance(pursuer_position, target_position) <= self.scenario.hit_radius_m:
            next_state.status = "intercepted"
            events.append(WorldEvent("intercepted", ("pursuer", "target")))
        elif (index == len(points) - 1 and
              distance(target_position, points[-1]) <= self.scenario.target.waypoint_radius_m):
            next_state.status = "target_arrived"
            events.append(WorldEvent("target_arrived", ("target",)))
        elif next_state.time_s >= self.scenario.max_time_s:
            next_state.status = "timeout"
            events.append(WorldEvent("timeout"))
        self.state = next_state
        self.last_events = tuple(events)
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
            "status": state.status,
            "pursuer_aim_point_m": state.pursuer_aim_point_m,
            "pursuer_seeker_boresight_m": state.pursuer_seeker_boresight_m,
        }

    def mission_record(self):
        return {
            "type": "MISSION",
            "waypoints": self.scenario.target.waypoints,
            "final_target_m": self.scenario.target.final_target_m,
            "ground_radars": tuple({
                "source_id": radar.source_id,
                "position_m": radar.position_m,
                "range_m": radar.range_m,
            } for radar in self.scenario.ground_radars),
        }


class Simulation(World):
    """Backward-compatible name retained for existing callers and replays."""
