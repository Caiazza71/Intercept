import json
import unittest

from simhost.serial_transport import SerialControllerAdapter


class FakeSerial:
    def __init__(self, lines=()):
        self.lines = [line.encode("utf-8") + b"\n" for line in lines]
        self.writes = []
        self.closed = False

    @property
    def in_waiting(self):
        return len(self.lines)

    def readline(self):
        return self.lines.pop(0)

    def write(self, payload):
        self.writes.append(payload)

    def close(self):
        self.closed = True


class SerialTransportTests(unittest.TestCase):
    def test_registration_and_command_are_accepted(self):
        stream = FakeSerial((
            '{"version":1,"type":"REGISTER","role":"controller","source_id":"reference"}',
            '{"version":1,"type":"COMMAND","sequence":2,"acceleration_m_s2":[1,2,3]}',
        ))
        adapter = SerialControllerAdapter(stream=stream)
        adapter.poll()
        self.assertTrue(adapter.connected)
        self.assertEqual(adapter.fresh_command(1)["sequence"], 2)

    def test_sensor_frame_is_written_as_json_line(self):
        stream = FakeSerial((
            '{"version":1,"type":"REGISTER","role":"controller","source_id":"reference"}',
        ))
        adapter = SerialControllerAdapter(stream=stream)
        adapter.poll()
        self.assertTrue(adapter.send({
            "version": 1, "type": "SENSOR", "sequence": 0, "time_s": 0.0,
            "pursuer": {"position_m": [0, 0, 0], "velocity_m_s": [0, 0, 0]},
            "local_tracks": [],
        }))
        self.assertEqual(json.loads(stream.writes[0]), {
            "local_tracks": [], "pursuer": {"position_m": [0, 0, 0],
            "velocity_m_s": [0, 0, 0]}, "sequence": 0, "time_s": 0.0,
            "type": "SENSOR", "version": 1})


if __name__ == "__main__":
    unittest.main()
