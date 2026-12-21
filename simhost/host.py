"""TCP publishing loop for the 3D simulation."""
import json
import socket
import time


class Host:
    def __init__(self, scenario, observer_port=50202, wait_for_connection=True,
                 output_directory="runs",
                 controller_name="rk4"):
        from controllers import create_controller
        from simhost.model import Simulation
        self.simulation = Simulation(scenario)
        from simhost.telemetry import TelemetryWriter
        self.telemetry = TelemetryWriter(output_directory, scenario)
        self.telemetry.write(self.simulation.state)
        self.controller = create_controller(controller_name)
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", observer_port))
        self.listener.listen(5)
        self.listener.setblocking(False)
        self.clients = []
        self.receive_buffers = {}
        self.wait_for_connection = wait_for_connection
        self.playing = not wait_for_connection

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
            if (self._send(client, self.simulation.mission_record()) and
                    self._send(client, self.simulation.state_record())):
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
                if any(line.strip() == b"PLAY" for line in lines):
                    self.playing = True
            except BlockingIOError:
                continue
            except (ConnectionError, OSError):
                client.close()
                self.clients.remove(client)
                self.receive_buffers.pop(client, None)

    def broadcast(self):
        active = []
        record = self.simulation.state_record()
        for client in self.clients:
            if self._send(client, record):
                active.append(client)
            else:
                client.close()
        self.clients = active

    def tick(self):
        self.accept()
        self.poll_controls()
        if not self.playing:
            return self.simulation.state
        state = self.simulation.step(self.controller.command_for(self.simulation.sensor()))
        self.telemetry.write(state)
        self.broadcast()
        return state

    def run(self, mode):
        next_deadline = time.monotonic()
        try:
            while self.simulation.state.status == "running":
                self.tick()
                if mode == "realtime":
                    if self.playing:
                        next_deadline += self.simulation.scenario.dt_s
                    else:
                        next_deadline = time.monotonic() + .02
                    delay = next_deadline - time.monotonic()
                    if delay > 0:
                        time.sleep(delay)
        finally:
            self.close()
        return self.simulation.state

    def close(self):
        for client in self.clients:
            client.close()
        self.receive_buffers.clear()
        self.listener.close()
        self.telemetry.close()
