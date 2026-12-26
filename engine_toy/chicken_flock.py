"""Flock controller and nonlinear carrier notebook for the Machine Sim coop."""

from math import prod
from pathlib import Path

import numpy as np

from chicken_coop import SPAWNS
from learning_chips import (AdamCard, MSE, Network, Port, _eager, assemble_forward,
                            compile_loss_card, invert_forward, mutate_connection)


FEATURES = 8
HIDDEN = 6
ACTIONS = 3
STEP_S = .10
INITIAL_CONNECTIONS = np.array([[1., 1., 1., 1., 1., 1., 0., 0.]])
INITIAL_NEURONS = np.array([[1., 1., 1., 1., 0., 0.]])
GENES = FEATURES + HIDDEN


def flock_policy(observation, connections, neurons, input_weight, hidden_bias, output_weight, output_bias):
    hidden = ((observation * connections) @ input_weight + hidden_bias).tanh() * neurons
    return hidden @ output_weight + output_bias


def network(birds=len(SPAWNS)):
    return Network("coop_flock", flock_policy, (
        Port("observation", (birds, FEATURES)), Port("connections", (birds, FEATURES)),
        Port("neurons", (birds, HIDDEN)),
        Port("input_weight", (FEATURES, HIDDEN), True), Port("hidden_bias", (1, HIDDEN), True),
        Port("output_weight", (HIDDEN, ACTIONS), True), Port("output_bias", (1, ACTIONS), True),
    ))


def initial_examples(birds=len(SPAWNS), seed=38):
    rng = np.random.default_rng(seed)
    weights = {
        "input_weight": rng.normal(0., .48, (FEATURES, HIDDEN)),
        "hidden_bias": rng.normal(0., .12, (1, HIDDEN)),
        "output_weight": rng.normal(0., .24, (HIDDEN, ACTIONS)),
        "output_bias": np.array([[0., 0., .38]]),
    }
    # Seed a weak forage response, with surplus neurons available for selection.
    weights["input_weight"][0, 0] = weights["input_weight"][1, 1] = 1.5
    weights["output_weight"][0, 0] = weights["output_weight"][1, 1] = 1.0
    return tuple({**weights, "observation": rng.uniform(-1., 1., (birds, FEATURES)),
                  "connections": np.broadcast_to(connections, (birds, FEATURES)).copy(),
                  "neurons": np.broadcast_to(neurons, (birds, HIDDEN)).copy()} for connections, neurons in (
                      (INITIAL_CONNECTIONS, INITIAL_NEURONS),
                      (mutate_connection(INITIAL_CONNECTIONS, seed=seed), np.ones((1, HIDDEN)))))


def reference_product(directory, nodus_root, turing_root, *, birds=len(SPAWNS)):
    from learning_rack import burn_nn_chip

    examples = initial_examples(birds)
    forward = assemble_forward(network(birds), examples, directory)
    reverse = invert_forward(forward, directory)
    # Carrier certification uses fixed action examples. Runtime selection scores actual simulated foraging.
    loss = compile_loss_card(MSE, tuple(
        {"prediction": _eager(flock_policy, example),
         "target": np.column_stack((example["observation"][:, :2], np.full(birds, .55)))}
        for example in examples), directory)
    return burn_nn_chip(forward, reverse, loss, AdamCard(accumulation=2, clipping=1.),
                        directory, nodus_root=nodus_root, turing_root=turing_root)


def flock_window(habitat, dt_s, prediction, sky, world, genome, started):
    """One graph-clocked window between the carrier's observations and replies, on arrays: what the carrier sees next, the hens'
    poses, the metrics, and the world and genomes after it."""
    if started:
        world, genome = habitat.advance(world, genome, prediction, dt_s, sky)
    else:
        world, genome = habitat.initial_columns(), habitat.initial_genomes()
    return (*habitat.outputs(world, genome, sky), world, genome)


def controller(dt_s, prediction, range_open, hen_count, sky, world, genome, started):
    """The row: its ports of many lanes are bytes (little-endian float64, as pcb.PACK), its work is flock_window's."""
    from chicken_ecology import habitat_layout

    habitat = habitat_layout(int(hen_count), bool(range_open))
    lanes = {"prediction": (habitat.agents, ACTIONS), "sky": (2,), "world": habitat.shape, "genome": (habitat.agents, GENES)}
    prediction, sky, world, genome = (np.frombuffer(data, dtype="<f8").reshape(shape).copy() if len(data) else np.zeros(shape)
                                      for data, shape in zip((prediction, sky, world, genome), lanes.values(), strict=True))
    observation, connections, neurons, pose, metrics, world, genome = flock_window(
        habitat, dt_s, prediction, sky, world, genome, bool(started))
    packed = [np.asarray(value, dtype="<f8").tobytes() for value in (observation, connections, neurons, pose, world, genome)]
    return (*packed[:4], *map(float, metrics), *packed[4:], 1.)


def board(hen_count):
    import pcb
    from chicken_ecology import layout

    agents, world = layout(hen_count)
    metrics = ("mucked_pct", "mean_wellness", "hopper_kg", "total_stock_kg", "hen_stock_kg",
               "plant_stock_kg", "insect_stock_kg", "decomposer_stock_kg", "waste_kg", "soil_nutrient_kg",
               "imported_stock_kg", "live_hens", "live_plants", "live_insects", "live_decomposers",
               "removed_stock_kg", "cleaning_due", "worker_quality", "temperature_c", "rain_mm_h",
               "daylight", "coop_elapsed_s")
    sizes = {"dt_s": 1, "prediction": agents * ACTIONS, "range_open": 1, "hen_count": 1, "sky": 2,
             "observation": agents * FEATURES, "connections": agents * FEATURES,
             "neurons": agents * HIDDEN, "pose": hen_count * 5, **dict.fromkeys(metrics, 1),
             "world": prod(world), "genome": agents * GENES, "started": 1}
    pins = tuple(pcb.Pin(name, direction, pcb.Signal("f64", lanes=sizes[name]))
                 for direction, names in (("in", ("dt_s", "prediction", "range_open", "hen_count", "sky")),
                     ("out", ("observation", "connections", "neurons", "pose", *metrics)),
                     ("state", ("world", "genome", "started"))) for name in names)
    chip = pcb.Chip("controller", "python", pins, source="chicken_flock:controller")
    return pcb.Machine("chicken_flock", [pcb.Board("card", [chip])])


def write_controller(out, hen_count):
    import pcb

    machine = board(hen_count)
    pcb.check_python_chips(machine)
    folder = Path(out) / "chicken-flock"
    descriptor, = pcb.write_python_rows(machine, folder)
    schema = folder / "controller.class.txt"
    pins = machine.boards[0].chips[0].pins
    schema.write_text("nodus.table-class.v1\nclass ChickenFlock\n" +
                      "".join(f"field {pin.name} float64 {pin.signal.lanes}\n" for pin in pins), encoding="utf-8")
    return descriptor, schema
