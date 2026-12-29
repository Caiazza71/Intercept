import socket
import time
import unittest
from unittest import mock

from viewer import live_connection
from viewer.live_connection import LiveConnection


class LiveConnectionTests(unittest.TestCase):
    def setUp(self):
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.listener.settimeout(5)
        self.addCleanup(self.listener.close)
        self.connection = LiveConnection(port=self.listener.getsockname()[1])
        self.addCleanup(self.connection.close)

    def accept(self):
        client, _ = self.listener.accept()
        client.settimeout(5)
        self.addCleanup(client.close)
        return client

    def next_record(self):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            for record in self.connection.drain():
                return record
            time.sleep(0.01)
        self.fail("no record received")

    def test_idle_host_does_not_time_out(self):
        with mock.patch.object(live_connection, "CONNECT_TIMEOUT_S", 0.1):
            self.connection.connect()
            client = self.accept()
            time.sleep(0.4)
            client.sendall(b'{"type":"STATE"}\n')
            self.assertEqual(self.next_record(), {"type": "STATE"})

    def test_second_connect_is_rejected_and_commands_are_sent(self):
        self.assertTrue(self.connection.connect())
        self.assertFalse(self.connection.connect())
        client = self.accept()
        client.sendall(b'{"type":"STATE"}\n')
        self.next_record()
        self.connection.send("PLAY")
        self.assertEqual(client.recv(64), b"PLAY\n")

    def test_host_close_reports_disconnect_and_allows_reconnect(self):
        self.connection.connect()
        self.accept().close()
        self.assertEqual(self.next_record()["type"], "DISCONNECTED")
        self.assertFalse(self.connection.connected)
        self.assertTrue(self.connection.connect())
        self.accept()

    def test_send_requires_connection(self):
        with self.assertRaises(OSError):
            self.connection.send("PLAY")

    def test_refused_connection_reports_error(self):
        self.listener.close()
        self.connection.connect()
        self.assertEqual(self.next_record()["type"], "ERROR")


if __name__ == "__main__":
    unittest.main()
