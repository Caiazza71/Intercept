"""Interchangeable 3D guidance controllers."""

from controllers.direct_pursuit import DirectPursuitController
from controllers.rk4_intercept import Rk4InterceptController


def create_controller(name):
    controllers = {
        "direct": DirectPursuitController,
        "rk4": Rk4InterceptController,
    }
    try:
        return controllers[name]()
    except KeyError as error:
        raise ValueError("unknown controller: {}".format(name)) from error
