"""RK4 integration primitive available to controller implementations."""


def add(first, second):
    return tuple(a + b for a, b in zip(first, second))


def scale(vector, factor):
    return tuple(value * factor for value in vector)


def step(position, velocity, acceleration, dt_s):
    """Integrate a constant acceleration command with a fourth-order RK4 step."""
    k1_position, k1_velocity = velocity, acceleration
    k2_position, k2_velocity = add(velocity, scale(k1_velocity, dt_s / 2.0)), acceleration
    k3_position, k3_velocity = add(velocity, scale(k2_velocity, dt_s / 2.0)), acceleration
    k4_position, k4_velocity = add(velocity, scale(k3_velocity, dt_s)), acceleration
    weighted_position = add(add(k1_position, scale(k2_position, 2.0)),
                            add(scale(k3_position, 2.0), k4_position))
    weighted_velocity = add(add(k1_velocity, scale(k2_velocity, 2.0)),
                            add(scale(k3_velocity, 2.0), k4_velocity))
    return (add(position, scale(weighted_position, dt_s / 6.0)),
            add(velocity, scale(weighted_velocity, dt_s / 6.0)))
