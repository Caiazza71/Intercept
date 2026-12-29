"""UI-neutral TCP connection to a live simulation host."""
import json
import queue
import socket
import threading


CONNECT_TIMEOUT_S = 3


class LiveConnection:
    """Receive observer records on a thread and queue them for the UI thread.

    Besides host records, the queue carries two local record types: ERROR with a
    message, and DISCONNECTED once the host closes an established connection.
    """

    def __init__(self, host="127.0.0.1", port=50202):
        self.host = host
        self.port = port
        self._records = queue.Queue()
        self._lock = threading.Lock()
        self._socket = None
        self._active = False

    @property
    def connected(self):
        return self._socket is not None

    def connect(self):
        """Connect in the background; return False if already active."""
        with self._lock:
            if self._active:
                return False
            self._active = True
        threading.Thread(target=self._receive, daemon=True).start()
        return True

    def send(self, command):
        """Send one command line, raising OSError when it cannot be sent."""
        connection = self._socket
        if connection is None:
            raise OSError("not connected")
        connection.sendall((command + "\n").encode("utf-8"))

    def drain(self):
        """Yield every record received since the previous call."""
        while True:
            try:
                yield self._records.get_nowait()
            except queue.Empty:
                return

    def close(self):
        connection = self._socket
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def _receive(self):
        outcome = {"type": "DISCONNECTED"}
        try:
            with socket.create_connection(
                    (self.host, self.port), timeout=CONNECT_TIMEOUT_S) as connection:
                # The timeout is for connecting only; a paused host sends nothing.
                connection.settimeout(None)
                self._socket = connection
                with connection.makefile("r", encoding="utf-8") as stream:
                    for line in stream:
                        self._records.put(json.loads(line))
        except (OSError, ValueError) as error:
            outcome = {"type": "ERROR", "message": str(error)}
        finally:
            with self._lock:
                self._socket = None
                self._active = False
            self._records.put(outcome)
