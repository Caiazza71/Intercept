import socket
import tempfile
import unittest

from simhost.host import Host
from simhost.model import PursuerConfig, Scenario, TargetConfig


class HostTests(unittest.TestCase):
    def scenario(self):
        return Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((50, 0, 0), 10, ((25, 0, 10),), (0, 0, 0), .1))

    def make_host(self, **kwargs):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        return Host(self.scenario(), observer_port=0, output_directory=directory.name, **kwargs)

    def test_observer_receives_mission_and_state(self):
        host = self.make_host()
        client = socket.create_connection(host.listener.getsockname())
        client.settimeout(1)
        try:
            host.tick()
            payload = client.recv(4096).decode("ascii")
            self.assertIn('"type":"MISSION"', payload)
            self.assertIn('"type":"STATE"', payload)
        finally:
            client.close()
            host.close()

    def test_realtime_gate_waits_for_connection_and_play_command(self):
        host = self.make_host()
        client = socket.create_connection(host.listener.getsockname())
        client.settimeout(1)
        try:
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 0)
            client.recv(4096)
            client.sendall(b"PLAY\n")
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 1)
        finally:
            client.close()
            host.close()

    def test_no_wait_mode_steps_without_an_observer(self):
        host = self.make_host(wait_for_connection=False)
        try:
            host.tick()
            self.assertEqual(host.simulation.state.sequence, 1)
        finally:
            host.close()


if __name__ == "__main__":
    unittest.main()
