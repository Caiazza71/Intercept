"""TCP publishing loop for the 3D simulation."""
import json
import socket
import time

from simhost import observer_protocol

class RealtimePacer:
    """Pace fixed simulation steps without ever changing the simulation dt."""

    def __init__(self, dt_s, clock=time.monotonic, sleep=time.sleep):
        self.dt_s = dt_s
        self.clock = clock
        self.sleep = sleep
        self.next_deadline_s = None
        self.overrun_count = 0
        self.last_overrun_s = 0.0

    def pace(self):
        now = self.clock()
        if self.next_deadline_s is None:
            self.next_deadline_s = now
        self.next_deadline_s += self.dt_s
        delay_s = self.next_deadline_s - now
        if delay_s > 0.0:
            self.sleep(delay_s)
            self.last_overrun_s = 0.0
        else:
            self.overrun_count += 1
            self.last_overrun_s = -delay_s
            # Avoid a runaway catch-up loop while retaining the fixed tick dt.
            self.next_deadline_s = now


class Host:
    def __init__(self, scenario, observer_port=50202, wait_for_connection=True,
                 output_directory="runs",
                 web_port=None):
        from simhost.world import World
        self.simulation = World(scenario)
        self.output_directory = output_directory
        from simhost.telemetry import TelemetryWriter
        self.telemetry = TelemetryWriter(
            output_directory, scenario, self.simulation.display_mission_waypoints(),
            self.simulation.target_entity.show_mission_route,
            self.simulation.target_entity.altitude_plane_m)
        self.telemetry.write(self.simulation.state)
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", observer_port))
        self.listener.listen(5)
        self.listener.setblocking(False)
        self.clients = []
        self.receive_buffers = {}
        self.wait_for_connection = wait_for_connection
        self.playing = not wait_for_connection
        self.realtime_pacer = RealtimePacer(scenario.dt_s)
        self.web_server = None
        if web_port is not None:
            from simhost.web_server import WebViewerServer
            self.web_server = WebViewerServer(self, web_port)
            self.web_server.start()

    @staticmethod
    def _encode(record):
        return (json.dumps(record, separators=(",", ":")) + "\n").encode("ascii")

    def _send(self, client, record):
        try:
            return client.send(self._encode(record)) == len(self._encode(record))
        except (BlockingIOError, BrokenPipeError, ConnectionError, OSError):
            return False

    def accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except BlockingIOError:
                return
            client.setblocking(False)
            if (self._send(client, observer_protocol.mission(
                    self.simulation.scenario, self.simulation.display_mission_waypoints(),
                    self.simulation.target_entity.show_mission_route,
                    self.simulation.target_entity.altitude_plane_m)) and
                    self._send(client, observer_protocol.state(self.simulation))):
                self.clients.append(client)
                self.receive_buffers[client] = b""
            else:
                client.close()

    def poll_controls(self):
        for client in list(self.clients):
            try:
                payload = client.recv(1024)
                if not payload:
                    raise ConnectionError
                buffer = self.receive_buffers[client] + payload
                lines = buffer.split(b"\n")
                self.receive_buffers[client] = lines.pop()
                for line in lines:
                    command = line.decode("utf-8", errors="replace").strip()
                    if command == "PLAY":
                        self.playing = True
                    elif command.startswith("LOAD_SCENARIO "):
                        self.load_scenario(command.partition(" ")[2])
            except BlockingIOError:
                continue
            except (ConnectionError, OSError):
                client.close()
                self.clients.remove(client)
                self.receive_buffers.pop(client, None)

    def broadcast(self):
        self.broadcast_record(observer_protocol.state(self.simulation))

    def broadcast_record(self, record):
        active = []
        for client in self.clients:
            if self._send(client, record):
                active.append(client)
            else:
                client.close()
        self.clients = active

    def timing_record(self):
        return {
            "type": "TIMING",
            "overrun_count": self.realtime_pacer.overrun_count,
            "last_overrun_s": self.realtime_pacer.last_overrun_s,
        }

    def load_scenario(self, path):
        """Replace the paused world with a locally selected scenario file."""
        from simhost.model import Scenario
        from simhost.telemetry import TelemetryWriter
        from simhost.world import World
        scenario = Scenario.from_file(path)
        self.telemetry.close()
        self.simulation = World(scenario)
        self.telemetry = TelemetryWriter(
            self.output_directory, scenario, self.simulation.display_mission_waypoints(),
            self.simulation.target_entity.show_mission_route,
            self.simulation.target_entity.altitude_plane_m)
        self.telemetry.write(self.simulation.state)
        self.realtime_pacer = RealtimePacer(scenario.dt_s)
        self.playing = False
        self.broadcast_record(observer_protocol.mission(
            scenario, self.simulation.display_mission_waypoints(),
            self.simulation.target_entity.show_mission_route,
            self.simulation.target_entity.altitude_plane_m))
        self.broadcast()

    def observer_mission(self):
        return observer_protocol.mission(
            self.simulation.scenario, self.simulation.display_mission_waypoints(),
            self.simulation.target_entity.show_mission_route,
            self.simulation.target_entity.altitude_plane_m)

    def observer_state(self):
        return observer_protocol.state(self.simulation)

    def observer_events(self):
        state = self.simulation.state
        return [observer_protocol.event(event, state.sequence, state.time_s)
                for event in self.simulation.last_events]

    def observer_timing(self):
        state = self.simulation.state
        return observer_protocol.timing(self.timing_record(), state.sequence, state.time_s)

    def tick(self):
        self.accept()
        self.poll_controls()
        if not self.playing:
            return self.simulation.state
        state = self.simulation.step()
        self.telemetry.write(state)
        if state.status != "running":
            self.broadcast_record(observer_protocol.run(self.telemetry.csv_path))
        self.broadcast()
        for world_event in self.simulation.last_events:
            self.broadcast_record(observer_protocol.event(
                world_event, state.sequence, state.time_s))
        self.broadcast_record(observer_protocol.timing(
            self.timing_record(), state.sequence, state.time_s))
        return state

    def run(self, mode):
        try:
            while self.simulation.state.status == "running":
                self.tick()
                if mode == "realtime":
                    if self.playing:
                        self.realtime_pacer.pace()
                    else:
                        time.sleep(.02)
        finally:
            self.close()
        return self.simulation.state

    def close(self):
        for client in self.clients:
            client.close()
        self.receive_buffers.clear()
        self.listener.close()
        if self.web_server:
            self.web_server.close()
        self.telemetry.close()
