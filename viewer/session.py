"""UI-neutral live and replay state for simulation viewers."""
import json
import os

from simhost.replay import load_state_records


class ViewerSession:
    """Own viewer data state without depending on a rendering toolkit."""

    def __init__(self):
        self.mode = "live"
        self.records = []
        self.replay_index = 0
        self.live_state = None
        self.live_finished = False
        self.live_replay_path = None
        self.waypoints = []
        self.final_target_m = None
        self.ground_radars = []
        self.pursuer_seeker = None
        self.show_mission_route = True
        self.altitude_plane_m = None

    @property
    def current_state(self):
        if self.mode == "replay":
            return self.records[self.replay_index] if self.records else None
        return self.live_state

    def reset_live(self):
        self.mode = "live"
        self.records = []
        self.replay_index = 0
        self.live_state = None
        self.live_finished = False
        self.live_replay_path = None
        self._reset_mission()

    def load_replay(self, csv_path, seek_end=False):
        self.mode = "replay"
        self.records = load_state_records(csv_path)
        self.replay_index = len(self.records) - 1 if seek_end and self.records else 0
        self._load_metadata(os.path.splitext(csv_path)[0] + ".json")
        return self.current_state

    def step_replay(self, amount):
        if not self.records:
            return None
        self.replay_index = max(0, min(len(self.records) - 1,
                                       self.replay_index + amount))
        return self.current_state

    def apply_live_record(self, record):
        """Apply one viewer-neutral observer record received from the host."""
        record_type = record["type"]
        if record_type == "MISSION":
            self._apply_mission(record)
        elif record_type == "STATE":
            self.live_state = record
            self.live_finished = record.get("status") != "running"
        elif record_type == "RUN":
            self.live_replay_path = record.get("telemetry_csv",
                                               record.get("telemetry_path"))
        return self.current_state

    def _load_metadata(self, path):
        self._reset_mission()
        if not os.path.exists(path):
            return
        with open(path) as handle:
            metadata = json.load(handle)
        self.waypoints = [tuple(point) for point in metadata.get("target_waypoints", ())]
        final_target = metadata.get("target_final_target_m")
        self.final_target_m = tuple(final_target) if final_target else None
        self.ground_radars = metadata.get("ground_radars", [])
        self.pursuer_seeker = metadata.get("pursuer_seeker")
        self.show_mission_route = metadata.get("show_mission_route", True)
        self.altitude_plane_m = metadata.get("altitude_plane_m")

    def _apply_mission(self, record):
        self.waypoints = [tuple(point) for point in record.get("waypoints", ())]
        final_target = record.get("final_target_m")
        self.final_target_m = tuple(final_target) if final_target else None
        self.ground_radars = record.get("ground_radars", [])
        self.pursuer_seeker = record.get("pursuer_seeker")
        self.show_mission_route = record.get("show_mission_route", True)
        self.altitude_plane_m = record.get("altitude_plane_m")

    def _reset_mission(self):
        self.waypoints = []
        self.final_target_m = None
        self.ground_radars = []
        self.pursuer_seeker = None
        self.show_mission_route = True
        self.altitude_plane_m = None
