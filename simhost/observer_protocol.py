"""Versioned viewer-neutral records for live observers and future web clients."""


VERSION = 1


def _entities(scenario):
    """Describe current entity roles without binding observers to field names."""
    return (
        {
            "id": scenario.pursuer.entity_id,
            "title": scenario.pursuer.title,
            "program": "pursuer",
            "designation": scenario.pursuer.designation,
        },
        {
            "id": scenario.target.entity_id,
            "title": scenario.target.title,
            "program": "target",
            "designation": scenario.target.designation,
        },
    )


def _sensors(scenario):
    """Return viewer metadata for every currently supported sensor source."""
    return tuple({
        "id": radar.source_id,
        "type": "ground_radar",
        "position_m": radar.position_m,
        "range_m": radar.range_m,
    } for radar in scenario.ground_radars) + (
        {
            "id": "local-seeker",
            "type": "seeker",
            "owner_entity_id": scenario.pursuer.entity_id,
            "range_m": scenario.pursuer.seeker_range_m,
            "field_of_view_deg": scenario.pursuer.seeker_fov_deg,
            "slew_limit_deg": scenario.pursuer.seeker_slew_deg,
        },
    )


def _state_entities(world):
    state = world.state
    return (
        {
            "id": world.scenario.pursuer.entity_id,
            "title": world.scenario.pursuer.title,
            "program": "pursuer",
            "designation": world.scenario.pursuer.designation,
            "position_m": state.pursuer_position_m,
            "velocity_m_s": state.pursuer_velocity_m_s,
        },
        {
            "id": world.scenario.target.entity_id,
            "title": world.scenario.target.title,
            "program": "target",
            "designation": world.scenario.target.designation,
            "position_m": state.target_position_m,
            "velocity_m_s": state.target_velocity_m_s,
        },
    )


def mission(scenario, waypoints=None, show_mission_route=True, altitude_plane_m=None):
    return {
        "version": VERSION,
        "type": "MISSION",
        "entities": _entities(scenario),
        "sensors": _sensors(scenario),
        "waypoints": tuple(waypoints or scenario.target.waypoints),
        "show_mission_route": show_mission_route,
        "altitude_plane_m": altitude_plane_m,
        "final_target_m": scenario.target.final_target_m,
        "ground_radars": tuple({
            "source_id": radar.source_id,
            "position_m": radar.position_m,
            "range_m": radar.range_m,
        } for radar in scenario.ground_radars),
        "pursuer_seeker": {
            "range_m": scenario.pursuer.seeker_range_m,
            "field_of_view_deg": scenario.pursuer.seeker_fov_deg,
            "slew_limit_deg": scenario.pursuer.seeker_slew_deg,
        },
    }


def state(world):
    current = world.state
    return {
        "version": VERSION,
        "type": "STATE",
        "entities": _state_entities(world),
        "sequence": current.sequence,
        "time_s": current.time_s,
        "pursuer_position_m": current.pursuer_position_m,
        "pursuer_velocity_m_s": current.pursuer_velocity_m_s,
        "target_position_m": current.target_position_m,
        "target_velocity_m_s": current.target_velocity_m_s,
        "target_waypoint_index": current.target_waypoint_index,
        "status": current.status,
        "pursuer_aim_point_m": current.pursuer_aim_point_m,
        "pursuer_seeker_boresight_m": current.pursuer_seeker_boresight_m,
    }


def event(world_event, sequence, time_s):
    return {
        "version": VERSION,
        "type": "EVENT",
        "sequence": sequence,
        "time_s": time_s,
        "event": world_event.kind,
        "entity_ids": world_event.entity_ids,
        "details": dict(world_event.details),
    }


def timing(record, sequence, time_s):
    return {
        "version": VERSION,
        "type": "TIMING",
        "sequence": sequence,
        "time_s": time_s,
        "overrun_count": record["overrun_count"],
        "last_overrun_s": record["last_overrun_s"],
    }


def run(csv_path):
    return {
        "version": VERSION,
        "type": "RUN",
        "telemetry_csv": csv_path,
    }
