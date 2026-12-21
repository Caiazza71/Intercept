"""Optional USB serial adapter for external controller programs."""
import time

from simhost.protocol import ProtocolError, encode, parse


class SerialControllerAdapter:
    def __init__(self, port=None, baudrate=115200, stream=None):
        if stream is None and port:
            try:
                import serial
            except ImportError as error:
                raise RuntimeError("pyserial is required for --serial-port") from error
            stream = serial.Serial(port, baudrate=baudrate, timeout=0, write_timeout=0)
        self.stream = stream
        self.controller_id = None
        self.last_command = None
        self.last_command_at = 0.0
        self.last_diagnostic = None
        self.last_diagnostic_at = 0.0
        self.events = []

    @property
    def connected(self):
        return self.stream is not None and self.controller_id is not None

    def poll(self):
        if not self.stream:
            return
        while getattr(self.stream, "in_waiting", 0):
            line = self.stream.readline().decode("utf-8", errors="replace").strip()
            if not line:
                continue
            try:
                frame = parse(line)
                if frame["type"] == "REGISTER":
                    if frame["role"] != "controller":
                        self.events.append("ignored non-controller registration")
                    else:
                        self.controller_id = frame["source_id"]
                        self.events.append("controller registered: {}".format(self.controller_id))
                elif frame["type"] == "COMMAND" and self.controller_id:
                    self.last_command = frame
                    self.last_command_at = time.monotonic()
                elif frame["type"] == "DIAGNOSTIC" and self.controller_id:
                    self.last_diagnostic = frame
                    self.last_diagnostic_at = time.monotonic()
                else:
                    self.events.append("ignored unexpected serial frame")
            except ProtocolError as error:
                self.events.append("ignored invalid serial frame: {}".format(error))

    def send(self, frame):
        if not self.connected:
            return False
        try:
            self.stream.write((encode(frame) + "\n").encode("utf-8"))
            return True
        except OSError:
            self.events.append("failed serial write")
            return False

    def fresh_command(self, timeout_s):
        if self.last_command and time.monotonic() - self.last_command_at <= timeout_s:
            return self.last_command
        return None

    def close(self):
        if self.stream:
            self.stream.close()
