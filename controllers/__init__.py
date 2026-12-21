"""Interchangeable 3D guidance controllers."""

from controllers.direct_pursuit import DirectPursuitController
from controllers.rk4_intercept import Rk4InterceptController
from controllers.target_waypoint import WaypointTargetController
from controllers.target_randomized_waypoint import RandomizedWaypointTargetController
from controllers.target_top_down import TopDownTargetController
from controllers.target_ground_follow import GroundFollowTargetController
from controllers.ground_follow_pursuit import GroundFollowPursuitController


def create_controller(name, parameters=None):
    controllers = {
        "direct": DirectPursuitController,
        "rk4": Rk4InterceptController,
        "ground-follow": GroundFollowPursuitController,
    }
    try:
        return controllers[name](parameters or {}) if name == "ground-follow" else controllers[name]()
    except KeyError as error:
        raise ValueError("unknown controller: {}".format(name)) from error


def create_target_controller(name):
    controllers = {
        "waypoint": WaypointTargetController,
        "randomized-waypoint": RandomizedWaypointTargetController,
        "top-down": TopDownTargetController,
        "ground-follow": GroundFollowTargetController,
    }
    try:
        return controllers[name]()
    except KeyError as error:
        raise ValueError("unknown target controller: {}".format(name)) from error
