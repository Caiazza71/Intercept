"""Shared loader for authoritative 3D CSV replay state records."""
import csv


def load_state_records(path):
    """Load telemetry CSV rows into the state shape used by live observers."""
    with open(path, newline="") as handle:
        rows = list(csv.DictReader(handle))
    records = []
    for row in rows:
        records.append({
            "type": "STATE",
            "sequence": int(row["sequence"]),
            "time_s": float(row["time_s"]),
            "pursuer_position_m": tuple(float(row[key]) for key in
                                        ("pursuer_x_m", "pursuer_y_m", "pursuer_z_m")),
            "pursuer_velocity_m_s": tuple(float(row[key]) for key in
                                          ("pursuer_vx_m_s", "pursuer_vy_m_s",
                                           "pursuer_vz_m_s")),
            "target_position_m": tuple(float(row[key]) for key in
                                      ("target_x_m", "target_y_m", "target_z_m")),
            "target_velocity_m_s": tuple(float(row[key]) for key in
                                        ("target_vx_m_s", "target_vy_m_s",
                                         "target_vz_m_s")),
            "target_waypoint_index": int(row["target_waypoint_index"]),
            "status": row["status"],
            "pursuer_aim_point_m": (tuple(float(row[key]) for key in
                                           ("pursuer_aim_x_m", "pursuer_aim_y_m",
                                            "pursuer_aim_z_m"))
                                     if row.get("pursuer_aim_x_m") else None),
            "pursuer_seeker_boresight_m": (tuple(float(row[key]) for key in
                                                  ("pursuer_boresight_x",
                                                   "pursuer_boresight_y",
                                                   "pursuer_boresight_z"))
                                             if row.get("pursuer_boresight_x") else None),
        })
    return records
