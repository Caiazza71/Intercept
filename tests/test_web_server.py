import json
import tempfile
import unittest
from urllib.request import urlopen

from simhost.host import Host
from simhost.model import PursuerConfig, Scenario, TargetConfig


class WebServerTests(unittest.TestCase):
    def test_http_state_endpoint_uses_observer_protocol(self):
        scenario = Scenario(
            "test", .1, 5, 1,
            PursuerConfig((0, 0, 0), 20),
            TargetConfig((50, 0, 0), 10, (), (0, 0, 0), .1))
        with tempfile.TemporaryDirectory() as directory:
            host = Host(scenario, observer_port=0, output_directory=directory, web_port=0)
            try:
                url = "http://127.0.0.1:{}/api/state".format(host.web_server.port)
                with urlopen(url, timeout=2) as response:
                    record = json.load(response)
                self.assertEqual(record["type"], "STATE")
                self.assertEqual(record["version"], 1)
            finally:
                host.close()


if __name__ == "__main__":
    unittest.main()
