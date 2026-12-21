"""Truth-to-observation boundary for entity-local and network sensor feeds."""
import math
import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Track:
    track_id: str
    source_id: str
    position_m: tuple
    velocity_m_s: tuple
    confidence: float = 1.0
    sample_time_s: float = 0.0
    designation: str = "foe"


@dataclass(frozen=True)
class ObservationFrame:
    recipient_id: str
    sample_time_s: float
    local_tracks: tuple = ()
    external_tracks: tuple = ()
    seeker_boresight: tuple = None

    def preferred_track(self, track_id="target"):
        return next((track for track in self.local_tracks + self.external_tracks
                     if track.track_id == track_id), None)

    def closest_track(self, position_m, designation="foe"):
        tracks = [track for track in self.local_tracks if track.designation == designation]
        if not tracks:
            tracks = [track for track in self.external_tracks if track.designation == designation]
        return min(tracks, key=lambda track: math.sqrt(sum(
            (a - b) ** 2 for a, b in zip(track.position_m, position_m)),), default=None)


class SensorSource:
    """Base interface implemented by future seeker, radar, and offboard sources."""
    source_id = ""
    is_local = False

    def observe(self, world_snapshot, recipient_id, sample_time_s, cue_tracks=()):
        raise NotImplementedError


class AttachedRangeSensor(SensorSource):
    """Deterministic range-only source mounted on a recipient entity."""

    is_local = True

    def __init__(self, source_id, recipient_id, max_range_m=float("inf"),
                 field_of_view_deg=360.0, slew_limit_deg=0.0):
        self.source_id = source_id
        self.recipient_id = recipient_id
        self.max_range_m = max_range_m
        self.field_of_view_deg = field_of_view_deg
        self.slew_limit_deg = slew_limit_deg

    def observe(self, world_snapshot, recipient_id, _sample_time_s, cue_tracks=()):
        if recipient_id != self.recipient_id:
            return ()
        observer = world_snapshot[recipient_id]
        speed = math.sqrt(sum(value * value for value in observer.velocity_m_s))
        boresight = tuple(value / speed for value in observer.velocity_m_s) if speed else None
        cue = next((track for track in cue_tracks if track.track_id == "target"), None)
        if boresight and cue and self.slew_limit_deg:
            cue_vector = tuple(target - origin for target, origin in zip(
                cue.position_m, observer.position_m))
            cue_range = math.sqrt(sum(value * value for value in cue_vector))
            if cue_range:
                cue_direction = tuple(value / cue_range for value in cue_vector)
                alignment = max(-1.0, min(1.0, sum(
                    a * b for a, b in zip(boresight, cue_direction))))
                angle = math.acos(alignment)
                slew = min(angle, math.radians(self.slew_limit_deg))
                if angle:
                    blend = slew / angle
                    shifted = tuple((1.0 - blend) * a + blend * b
                                    for a, b in zip(boresight, cue_direction))
                    shifted_length = math.sqrt(sum(value * value for value in shifted))
                    boresight = tuple(value / shifted_length for value in shifted)
        self.last_boresight = boresight
        tracks = []
        for entity in world_snapshot.values():
            if entity.entity_id == recipient_id:
                continue
            range_m = math.sqrt(sum(
                (a - b) ** 2 for a, b in zip(entity.position_m, observer.position_m)))
            in_fov = self.field_of_view_deg >= 360.0
            if not in_fov and boresight and range_m:
                direction_dot = sum(
                    (target - origin) * direction for target, origin, direction in zip(
                        entity.position_m, observer.position_m, boresight))
                in_fov = (direction_dot / range_m >=
                          math.cos(math.radians(self.field_of_view_deg / 2.0)))
            if range_m <= self.max_range_m and in_fov:
                tracks.append(Track(entity.entity_id, self.source_id, entity.position_m,
                                    entity.velocity_m_s,
                                    designation=entity.attributes.get("designation", "")))
        return tuple(tracks)


class ExternalRangeSensor(AttachedRangeSensor):
    """Simplified offboard source with a fixed observer location."""

    is_local = False

    def __init__(self, source_id, position_m, max_range_m=float("inf"),
                 position_noise_std_m=0.0, velocity_noise_std_m_s=0.0,
                 latency_s=0.0, seed=0):
        super().__init__(source_id, "", max_range_m)
        self.position_m = position_m
        self.position_noise_std_m = position_noise_std_m
        self.velocity_noise_std_m_s = velocity_noise_std_m_s
        self.latency_s = latency_s
        self.random = random.Random(seed)

    def observe(self, world_snapshot, _recipient_id, sample_time_s, cue_tracks=()):
        tracks = []
        for entity in world_snapshot.values():
            range_m = math.sqrt(sum(
                (a - b) ** 2 for a, b in zip(entity.position_m, self.position_m)))
            if range_m <= self.max_range_m:
                position = tuple(value + self.random.gauss(0.0, self.position_noise_std_m)
                                 for value in entity.position_m)
                velocity = tuple(value + self.random.gauss(
                    0.0, self.velocity_noise_std_m_s) for value in entity.velocity_m_s)
                tracks.append(Track(entity.entity_id, self.source_id, position, velocity,
                                    sample_time_s=sample_time_s,
                                    designation=entity.attributes.get("designation", "")))
        return tuple(tracks)


class SensorNetwork:
    def __init__(self, sources=()):
        self.sources = list(sources)
        self.pending = []

    def observe(self, world_snapshot, recipients, sample_time_s):
        frames = {}
        for recipient_id in recipients:
            local, external = [], []
            due = []
            for delivery in self.pending:
                if delivery[0] <= sample_time_s and delivery[1] == recipient_id:
                    (local if delivery[2] else external).extend(delivery[3])
                else:
                    due.append(delivery)
            self.pending = due
            for source in self.sources:
                if source.is_local:
                    continue
                tracks = source.observe(world_snapshot, recipient_id, sample_time_s)
                latency_s = getattr(source, "latency_s", 0.0)
                if latency_s:
                    self.pending.append(
                        (sample_time_s + latency_s, recipient_id, source.is_local, tracks))
                else:
                    (local if source.is_local else external).extend(tracks)
            for source in self.sources:
                if not source.is_local:
                    continue
                tracks = source.observe(world_snapshot, recipient_id, sample_time_s,
                                        cue_tracks=tuple(external))
                local.extend(tracks)
            boresight = next(
                (source.last_boresight for source in self.sources
                 if source.is_local and getattr(source, "last_boresight", None)),
                None)
            frames[recipient_id] = ObservationFrame(
                recipient_id, sample_time_s, tuple(local), tuple(external), boresight)
        return frames
