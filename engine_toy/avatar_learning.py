"""Resident avatar value network for the existing learning-rack carrier.

Each row describes an available pather action from the avatar's observation.
The output estimates discounted future game reward for that action.
The observation and target tensors are supplied by the game machine; the
learning carrier owns the weights and Adam state.
"""

import numpy as np

from learning_chips import (
    AdamCard, MSE, Network, Port, _eager, assemble_forward,
    compile_loss_card, invert_forward,
)
from learning_rack import burn_nn_chip


BATCH = 8
OBSERVATION = (
    "health", "mobility", "energy", "time_alive", "path_distance",
    "path_elevation", "portal_open", "portal_locked", "observed_threat_distance",
    "observed_threat_bearing_sin", "observed_threat_bearing_cos",
    "observed_cover", "recent_damage", "recent_visit_frequency",
    "destination_light", "action_kind",
)
HIDDEN = 24


def game_reward_equations():
    """Game-design reward law for confirmed events and actual simulation time.

    The engine supplies credited hits and received hits from native projectile
    receipts. The coefficients are adjustable game settings.
    """
    import sympy as sp
    seconds, survival_rate, confirmed_hits, hit_reward, received_hits, hit_penalty, alive, discount, future_value = sp.symbols(
        "seconds survival_rate confirmed_hits hit_reward received_hits hit_penalty alive discount future_value",
        real=True,
    )
    reward=seconds*survival_rate+confirmed_hits*hit_reward-received_hits*hit_penalty
    return (sp.Eq(sp.Symbol("step_reward"),reward),
            sp.Eq(sp.Symbol("training_target"),reward+alive*discount*future_value))


def compile_game_reward(directory):
    """Publish the authored survival/confirmed-hit reward law through the existing native law compiler."""
    import json
    from pathlib import Path
    from light_thermal import _compile
    directory=Path(directory)
    product=_compile(game_reward_equations(),"avatar_game_reward",directory)
    (directory/"avatar-reward-product.json").write_text(json.dumps({
        "library":product.library_path.name,"entry":product.name,
        "inputs":product.input_names,"outputs":product.output_names},indent=2),encoding="utf-8")
    return product


def survival_value(observation, input_weight, hidden_bias, output_weight, output_bias):
    hidden = (observation @ input_weight + hidden_bias).tanh()
    return hidden @ output_weight + output_bias


def network():
    return Network("avatar_survival", survival_value, (
        Port("observation", (BATCH, len(OBSERVATION))),
        Port("input_weight", (len(OBSERVATION), HIDDEN), True),
        Port("hidden_bias", (1, HIDDEN), True),
        Port("output_weight", (HIDDEN, 1), True),
        Port("output_bias", (1, 1), True),
    ))


def initial_examples(seed):
    rng = np.random.default_rng(seed)
    weights = {
        "input_weight": rng.normal(0., np.sqrt(2. / (len(OBSERVATION) + HIDDEN)),
                                   (len(OBSERVATION), HIDDEN)),
        "hidden_bias": np.zeros((1, HIDDEN)),
        "output_weight": rng.normal(0., np.sqrt(2. / (HIDDEN + 1)), (HIDDEN, 1)),
        "output_bias": np.zeros((1, 1)),
    }
    return tuple({**weights, "observation": rng.uniform(-1., 1., (BATCH, len(OBSERVATION)))}
                 for _ in range(2))


def reference_product(directory, nodus_root, turing_root, *, seed=29):
    """Certify forward, reverse, loss and native Adam on the existing carrier."""
    cases = initial_examples(seed)
    forward = assemble_forward(network(), cases, directory)
    reverse = invert_forward(forward, directory)
    # These are certification inputs for the loss socket. During play the
    # game machine supplies targets from simulated survival intervals.
    loss = compile_loss_card(MSE, (
        {"prediction": _eager(survival_value, case),
         "target": np.full((BATCH, 1), float(index + 1))}
        for index, case in enumerate(cases)
    ), directory)
    return burn_nn_chip(forward, reverse, loss, AdamCard(accumulation=2, clipping=1.),
                        directory, nodus_root=nodus_root, turing_root=turing_root)
