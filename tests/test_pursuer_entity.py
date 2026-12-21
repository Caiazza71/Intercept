import unittest

from controllers.direct_pursuit import DirectPursuitController
from entities.base import EntityState, StepContext, frozen_mapping
from entities.pursuer import PursuerEntity
from simhost.model import PursuerConfig
from simhost.sensor_network import ObservationFrame, Track


class PursuerEntityTests(unittest.TestCase):
    def test_direct_guidance_is_reported_in_entity_diagnostics(self):
        entity = PursuerEntity(PursuerConfig((0, 0, 0), 20), DirectPursuitController())
        context = StepContext(
            0, 0.0, .1, (0, 0, 0), frozen_mapping({
                "pursuer": EntityState("pursuer", "pursuer", (0, 0, 0), (20, 0, 0)),
                "target": EntityState("target", "target", (0, 20, 0), (0, 0, 0)),
            }), frozen_mapping({"observation_frame": ObservationFrame(
                "pursuer", 0.0,
                (Track("target", "seeker", (0, 20, 0), (0, 0, 0)),))}))
        result = entity.step(context)
        self.assertEqual(result.diagnostics["controller"], "direct")
        self.assertEqual(result.diagnostics["aim_point_m"], (0, 20, 0))
        self.assertNotEqual(result.next_state.velocity_m_s, (20, 0, 0))


if __name__ == "__main__":
    unittest.main()
