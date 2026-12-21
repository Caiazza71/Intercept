"""Immutable contracts shared by all simulation entities."""
from dataclasses import dataclass, field
from types import MappingProxyType


def frozen_mapping(values=None):
    """Copy a mapping so entities cannot alter a shared tick snapshot."""
    return MappingProxyType(dict(values or {}))


@dataclass(frozen=True)
class EntityState:
    entity_id: str
    kind: str
    position_m: tuple
    velocity_m_s: tuple
    attributes: object = field(default_factory=frozen_mapping)


@dataclass(frozen=True)
class WorldEvent:
    kind: str
    entity_ids: tuple = ()
    details: object = field(default_factory=frozen_mapping)


@dataclass(frozen=True)
class StepContext:
    tick: int
    time_s: float
    dt_s: float
    gravity_m_s2: tuple
    world_snapshot: object
    external_inputs: object = field(default_factory=frozen_mapping)


@dataclass(frozen=True)
class EntityResult:
    next_state: EntityState
    diagnostics: object = field(default_factory=frozen_mapping)
    events: tuple = ()
