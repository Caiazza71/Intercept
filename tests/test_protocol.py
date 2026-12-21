import unittest

from simhost.protocol import ProtocolError, encode, parse


class ProtocolTests(unittest.TestCase):
    def test_sensor_frame_round_trip(self):
        frame = {
            "version": 1, "type": "SENSOR", "sequence": 4, "time_s": .2,
            "pursuer": {"position_m": [0, 0, 0], "velocity_m_s": [1, 0, 0]},
            "local_tracks": [],
        }
        self.assertEqual(parse(encode(frame)), frame)

    def test_command_rejects_invalid_vector_shape(self):
        with self.assertRaises(ProtocolError):
            parse('{"version":1,"type":"COMMAND","sequence":1,"acceleration_m_s2":[1,2]}')

    def test_fusion_frame_requires_source_and_tracks(self):
        frame = {
            "version": 1, "type": "FUSION", "sequence": 4, "time_s": .2,
            "source_id": "radar-1", "tracks": [],
        }
        self.assertEqual(parse(encode(frame)), frame)


if __name__ == "__main__":
    unittest.main()
