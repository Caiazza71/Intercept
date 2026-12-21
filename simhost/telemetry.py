"""CSV telemetry for 3D replay."""
import csv
import json
import os
from datetime import datetime


FIELDS = (
    "sequence", "time_s",
    "pursuer_x_m", "pursuer_y_m", "pursuer_z_m",
    "pursuer_vx_m_s", "pursuer_vy_m_s", "pursuer_vz_m_s",
    "target_x_m", "target_y_m", "target_z_m",
    "target_vx_m_s", "target_vy_m_s", "target_vz_m_s",
    "target_waypoint_index", "status")


class TelemetryWriter:
    def __init__(self, directory, scenario):
        os.makedirs(directory, exist_ok=True)
        stamp = datetime.utcnow().strftime("%Y%m%dT%H%M%S%fZ")
        self.csv_path = os.path.join(directory, "run_{}.csv".format(stamp))
        self.metadata_path = os.path.join(directory, "run_{}.json".format(stamp))
        self.handle = open(self.csv_path, "w", newline="")
        self.writer = csv.DictWriter(self.handle, fieldnames=FIELDS)
        self.writer.writeheader()
        with open(self.metadata_path, "w") as handle:
            json.dump({
                "scenario": scenario.name,
                "target_waypoints": scenario.target.waypoints,
                "target_final_target_m": scenario.target.final_target_m,
                "created_utc": stamp,
            }, handle, indent=2)

    def write(self, state):
        pursuer_position = state.pursuer_position_m
        pursuer_velocity = state.pursuer_velocity_m_s
        target_position = state.target_position_m
        target_velocity = state.target_velocity_m_s
        self.writer.writerow({
            "sequence": state.sequence, "time_s": state.time_s,
            "pursuer_x_m": pursuer_position[0], "pursuer_y_m": pursuer_position[1],
            "pursuer_z_m": pursuer_position[2],
            "pursuer_vx_m_s": pursuer_velocity[0], "pursuer_vy_m_s": pursuer_velocity[1],
            "pursuer_vz_m_s": pursuer_velocity[2],
            "target_x_m": target_position[0], "target_y_m": target_position[1],
            "target_z_m": target_position[2],
            "target_vx_m_s": target_velocity[0], "target_vy_m_s": target_velocity[1],
            "target_vz_m_s": target_velocity[2],
            "target_waypoint_index": state.target_waypoint_index, "status": state.status,
        })
        # Keep replay frames available even if a realtime run is stopped early.
        self.handle.flush()

    def close(self):
        self.handle.close()
